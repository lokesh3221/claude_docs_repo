"""
storage.py — S3 read/write and PDF extraction.
"""

import boto3
import PyPDF2
from io import BytesIO
from datetime import datetime
from typing import Dict, Generator, List

from config import CHUNK_SIZE, OVERLAP_PAGES

s3_client = boto3.client('s3')


def download_bytes(bucket: str, key: str) -> bytes:
    """Download an S3 object and return its raw bytes."""
    try:
        response = s3_client.get_object(Bucket=bucket, Key=key)
        data = response['Body'].read()
        print(f"[OK] Downloaded {len(data):,} bytes from s3://{bucket}/{key}")
        return data
    except Exception as exc:
        print(f"[ERROR] S3 download failed [{key}]: {exc}")
        raise


def upload_text(bucket: str, key: str, content: str, content_type: str = 'text/plain') -> None:
    """Encode *content* as UTF-8 and PUT it to S3."""
    try:
        s3_client.put_object(
            Bucket=bucket,
            Key=key,
            Body=content.encode('utf-8'),
            ContentType=content_type,
            Metadata={
                'processed-by': 'sop-processor',
                'processed-at': datetime.now().isoformat(),
            }
        )
    except Exception as exc:
        print(f"[ERROR] S3 upload failed [{key}]: {exc}")
        raise


def delete_objects(bucket: str, keys: List[str]) -> None:
    """Best-effort deletion of a list of S3 keys (temp files)."""
    for key in keys:
        try:
            s3_client.delete_object(Bucket=bucket, Key=key)
            print(f"[OK] Deleted: {key}")
        except Exception as exc:
            print(f"[WARN] Could not delete {key}: {exc}")
    print(f"[OK] Cleanup done ({len(keys)} files attempted)")


def extract_pdf_content(pdf_bytes: bytes) -> Dict:
    """
    Parse *pdf_bytes* with PyPDF2 and return:
        {'total_pages': int, 'pages': [{'page_num': int, 'content': str}, ...]}
    """
    try:
        reader      = PyPDF2.PdfReader(BytesIO(pdf_bytes))
        total_pages = len(reader.pages)
        pages       = []

        for i in range(total_pages):
            try:
                text = reader.pages[i].extract_text()
                pages.append({
                    'page_num': i + 1,
                    'content':  text or f"[Page {i + 1}: Unable to extract text]",
                })
            except Exception as page_exc:
                print(f"[WARN] Page {i + 1} extraction error: {page_exc}")
                pages.append({
                    'page_num': i + 1,
                    'content':  f"[Page {i + 1}: Error extracting text]",
                })

        return {'total_pages': total_pages, 'pages': pages}

    except Exception as exc:
        print(f"[ERROR] PDF read error: {exc}")
        raise


def calculate_total_chunks(total_pages: int) -> int:
    """How many chunks will *total_pages* produce at current settings?"""
    return (total_pages + CHUNK_SIZE - OVERLAP_PAGES - 1) // (CHUNK_SIZE - OVERLAP_PAGES)


def generate_chunks(pdf_data: Dict) -> Generator[Dict, None, None]:
    """
    Yield dicts of the form:
        {'start': int, 'end': int, 'content': str}
    Each chunk overlaps the next by OVERLAP_PAGES pages.
    """
    pages       = pdf_data['pages']
    total_pages = pdf_data['total_pages']
    start       = 0

    while start < total_pages:
        end          = min(start + CHUNK_SIZE, total_pages)
        chunk_pages  = pages[start:end]
        chunk_text   = "\n\n".join(
            f"--- Page {p['page_num']} ---\n{p['content']}"
            for p in chunk_pages
        )

        yield {'start': start + 1, 'end': end, 'content': chunk_text}

        start = end - OVERLAP_PAGES if end < total_pages else end
