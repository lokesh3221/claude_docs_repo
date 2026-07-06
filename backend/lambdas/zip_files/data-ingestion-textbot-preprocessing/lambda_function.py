"""
handler.py — Lambda entry point and Claude (Bedrock) processing.

Module layout
─────────────
config.py   — constants, filename helpers, text cleaning, document assembly
storage.py  — S3 read/write/delete, PDF extraction, chunk generation
handler.py  — Lambda handler, Claude invocation, orchestration
"""

import json
import os
import boto3
from datetime import datetime
from urllib.parse import unquote_plus

from config import (
    INPUT_FOLDER,
    BEDROCK_REGION, MODEL_ID, MAX_OUTPUT_TOKENS,
    sanitize_filename, output_key_for, temp_key_for,
    clean_and_format_text, build_document,
)
from storage import (
    download_bytes, upload_text, delete_objects,
    extract_pdf_content, calculate_total_chunks, generate_chunks,
)

try:
    from config_loader import load_yaml_config
    from template_utils import render_template
except ImportError:
    load_yaml_config = None
    render_template = None

bedrock = boto3.client('bedrock-runtime', region_name=BEDROCK_REGION)


_DEFAULT_KB_CFG = {
    "system_prompt": (
        "You are an expert at transforming internal SOP documents into "
        "customer-facing knowledge base content. Your output will be used "
        "in a plain text format for a chatbot knowledge base."
    ),
    "strip_terms": [
        "internal CRM",
        "internal dashboard",
        "L1 agents",
        "L2 agents",
        "vendor portal",
    ],
    "keep_terms": [
        "Account",
        "Login",
        "Billing",
        "Subscription",
    ],
}

_DEFAULT_USER_TEMPLATE = """\
Transform pages {start}-{end} (chunk {chunk_num}/{total_chunks} of {total_pages} total pages) \
of this internal support SOP document.

**CRITICAL INSTRUCTIONS:**

1. REMOVE ALL INTERNAL TOOL REFERENCES:
{strip_list}

2. TRANSFORM TO CUSTOMER-FACING CONTENT:
   - Convert agent instructions to direct customer guidance
   - Keep: timelines, troubleshooting steps, feature explanations
   - Keep: {keep_list}
   - Keep: complaint reopening windows (4 days), wait times

3. OUTPUT FORMAT REQUIREMENTS:
   - Plain text format (NO markdown, NO special formatting)
   - Use simple section headers (NO # symbols)
   - Use simple line breaks for structure
   - NO bullet points, use numbered lists or simple paragraphs
   - NO bold, italic, or other formatting markers
   - Create clear Q&A format where applicable
   - Keep information concise and direct

4. CONTENT GUIDELINES:
   - Write in simple, clear English
   - Use short paragraphs (3-4 sentences max)
   - Remove redundancy
   - Make each section self-contained

**DOCUMENT CONTENT:**

{chunk_text}

**OUTPUT PLAIN TEXT CONTENT:**"""


def _load_kb_preprocessing_config() -> dict:
    if load_yaml_config is None:
        return _DEFAULT_KB_CFG
    cfg = load_yaml_config("prompts/kb_preprocessing.yaml", "KB_PREPROCESSING_S3_URI")
    return cfg or _DEFAULT_KB_CFG


def _build_prompts() -> tuple[str, str]:
    cfg = _load_kb_preprocessing_config()
    system_prompt = (cfg.get("system_prompt") or _DEFAULT_KB_CFG["system_prompt"]).strip()
    strip_terms = cfg.get("strip_terms") or _DEFAULT_KB_CFG["strip_terms"]
    keep_terms = cfg.get("keep_terms") or _DEFAULT_KB_CFG["keep_terms"]
    strip_list = "\n".join(f"   - {t}" for t in strip_terms)
    keep_list = ", ".join(keep_terms)
    user_template = cfg.get("user_prompt_template") or _DEFAULT_USER_TEMPLATE
    return system_prompt, user_template, strip_list, keep_list


SYSTEM_PROMPT, USER_PROMPT_TEMPLATE, _STRIP_LIST, _KEEP_LIST = _build_prompts()


def process_chunk_with_claude(
    chunk_text: str,
    start_page: int,
    end_page: int,
    total_pages: int,
    chunk_num: int,
    total_chunks: int,
) -> str:
    """Send one chunk to Claude via Bedrock and return the processed text."""
    prompt = USER_PROMPT_TEMPLATE.format(
        start=start_page, end=end_page,
        chunk_num=chunk_num, total_chunks=total_chunks,
        total_pages=total_pages, chunk_text=chunk_text,
        strip_list=_STRIP_LIST, keep_list=_KEEP_LIST,
    )

    try:
        response = bedrock.invoke_model(
            modelId=MODEL_ID,
            contentType='application/json',
            accept='application/json',
            body=json.dumps({
                "anthropic_version": "bedrock-2023-05-31",
                "max_tokens": MAX_OUTPUT_TOKENS,
                "system": SYSTEM_PROMPT,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.2,
                "top_p": 0.95,
            }),
        )
        body = json.loads(response['body'].read())
        return body['content'][0]['text']

    except Exception as exc:
        print(f"[ERROR] Claude invocation failed (chunk {chunk_num}): {exc}")
        raise


def _save_progress(bucket: str, original_key: str, chunks: list, chunk_num: int, total_chunks: int) -> str | None:
    """Persist intermediate results to S3 and return the temp key (or None on failure)."""
    try:
        stem     = sanitize_filename(os.path.splitext(os.path.basename(original_key))[0])
        temp_key = temp_key_for(stem, chunk_num, total_chunks)
        doc      = build_document(chunks, {'filename': stem, 'start_time': datetime.now().isoformat()})
        upload_text(bucket, temp_key, clean_and_format_text(doc))
        print(f"[INFO] Saved progress: {temp_key}")
        return temp_key
    except Exception as exc:
        print(f"[WARN] Could not save intermediate progress: {exc}")
        return None


def lambda_handler(event, context):
    temp_files: list[str] = []

    try:
        record = event['Records'][0]
        bucket = record['s3']['bucket']['name']
        key    = unquote_plus(record['s3']['object']['key'])

        print(f"[INFO] Bucket: {bucket}")
        print(f"[INFO] Key:    {key}")

        if not key.startswith(INPUT_FOLDER):
            print(f"[WARN] {key} not in input folder. Skipping.")
            return {'statusCode': 200, 'body': json.dumps('File not in input folder')}

        if not key.lower().endswith('.pdf'):
            print(f"[WARN] {key} is not a PDF. Skipping.")
            return {'statusCode': 200, 'body': json.dumps('File is not a PDF')}

        print(f"[INFO] Processing: {key}")
        file_info = {
            'original_key': key,
            'filename':     os.path.basename(key),
            'start_time':   datetime.now().isoformat(),
        }

        pdf_bytes = download_bytes(bucket, key)
        pdf_data  = extract_pdf_content(pdf_bytes)
        total_chunks = calculate_total_chunks(pdf_data['total_pages'])
        print(f"[INFO] {pdf_data['total_pages']} pages -> {total_chunks} chunks")

        processed_chunks: list[str] = []

        for chunk_num, chunk in enumerate(generate_chunks(pdf_data), 1):
            print(f"[INFO] Chunk {chunk_num}/{total_chunks}  (pages {chunk['start']}-{chunk['end']})")
            try:
                result = process_chunk_with_claude(
                    chunk['content'],
                    chunk['start'], chunk['end'],
                    pdf_data['total_pages'],
                    chunk_num, total_chunks,
                )
                processed_chunks.append(result)
                print(f"[OK] Chunk {chunk_num} done")
            except Exception as exc:
                print(f"[WARN] Chunk {chunk_num} failed: {exc}")
                processed_chunks.append(
                    f"\n\n[Error processing pages {chunk['start']}-{chunk['end']}]\n\n"
                )

            # Intermediate save every 5 chunks (except on the last)
            if len(processed_chunks) % 5 == 0 and len(processed_chunks) < total_chunks:
                temp_key = _save_progress(bucket, key, processed_chunks, chunk_num, total_chunks)
                if temp_key:
                    temp_files.append(temp_key)

        final_doc = clean_and_format_text(build_document(processed_chunks, file_info))
        stem       = sanitize_filename(os.path.splitext(file_info['filename'])[0])
        out_key    = output_key_for(stem)

        print(f"[INFO] Uploading -> {out_key}")
        upload_text(bucket, out_key, final_doc)

        if temp_files:
            print(f"[INFO] Cleaning up {len(temp_files)} temp file(s)")
            delete_objects(bucket, temp_files)

        print("[OK] Processing complete")
        return {
            'statusCode': 200,
            'body': json.dumps({
                'message':          'Document processed successfully',
                'input_file':       key,
                'output_file':      out_key,
                'pages':            pdf_data['total_pages'],
                'chunks_processed': len(processed_chunks),
                'total_chunks':     total_chunks,
                'temp_files_cleaned': len(temp_files),
            }),
        }

    except Exception as exc:
        import traceback
        print(f"[ERROR] Fatal error: {exc}")
        print(traceback.format_exc())

        try:
            if temp_files:
                delete_objects(bucket, temp_files)
        except Exception:
            pass

        return {
            'statusCode': 500,
            'body': json.dumps({'error': str(exc)}),
        }
