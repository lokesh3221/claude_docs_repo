import re
from datetime import datetime
import os 


BUCKET_NAME      = os.environ.get('KB_BUCKET_NAME')
INPUT_FOLDER     = 'Textbot_KB_Input/'
OUTPUT_FOLDER    = 'Textbot_KB/'
TEMP_FOLDER      = 'temp/'

BEDROCK_REGION   = os.environ.get('AWS_REGION') or os.environ.get('AWS_DEFAULT_REGION') or 'ap-south-1'
MODEL_ID         = os.environ.get('PROCESS_MODEL_ID')

CHUNK_SIZE       = 10
MAX_OUTPUT_TOKENS = 3500
OVERLAP_PAGES    = 1


def sanitize_filename(filename: str) -> str:
    """Strip special characters and collapse whitespace/underscores."""
    sanitized = re.sub(r'[^\w\s-]', '_', filename)
    sanitized = re.sub(r'[_\s]+', '_', sanitized)
    return sanitized.strip('_')


def output_key_for(original_name: str) -> str:
    """Build the S3 output key for a processed file."""
    ts   = datetime.now().strftime('%Y%m%d_%H%M%S')
    name = sanitize_filename(original_name)
    return f"{OUTPUT_FOLDER}processed_{ts}_{name}.txt"


def temp_key_for(filename: str, current_chunk: int, total_chunks: int) -> str:
    """Build the S3 key for an intermediate progress file."""
    ts   = datetime.now().strftime('%Y%m%d_%H%M%S')
    name = sanitize_filename(filename)
    return f"{TEMP_FOLDER}progress_{ts}_{current_chunk}of{total_chunks}_{name}.txt"


def clean_and_format_text(text: str) -> str:
    """
    Strip markdown and normalise whitespace for plain-text KB output.
    """
    rules = [
        # markdown headers
        (r'^#{1,6}\s+',                 '',    re.MULTILINE),
        # bold / italic
        (r'\*\*([^*]+)\*\*',            r'\1', 0),
        (r'\*([^*]+)\*',                r'\1', 0),
        (r'__([^_]+)__',                r'\1', 0),
        (r'_([^_]+)_',                  r'\1', 0),
        # links
        (r'\[([^\]]+)\]\([^\)]+\)',     r'\1', 0),
        # code blocks
        (r'```[^\n]*\n(.*?)```',        r'\1', re.DOTALL),
        (r'`([^`]+)`',                  r'\1', 0),
        # list markers
        (r'^\s*[-*+]\s+',               '',    re.MULTILINE),
        (r'^\s*\d+\.\s+',              '',    re.MULTILINE),
        # HTML tags
        (r'<[^>]+>',                    '',    0),
        # non-ASCII
        (r'[^\x00-\x7F]+',             ' ',   0),
        # excessive punctuation
        (r'[!]{2,}',                    '!',   0),
        (r'[?]{2,}',                    '?',   0),
        (r'[.]{4,}',                    '...',  0),
        # horizontal rules
        (r'^\s*[-*_]{3,}\s*$',         '',    re.MULTILINE),
        # excess blank lines
        (r'\n{4,}',                     '\n\n\n', 0),
        # multiple spaces
        (r' {2,}',                      ' ',   0),
        # space before punctuation
        (r'\s+([,.!?;:])',              r'\1', 0),
        # spacing after sentence-end before capital
        (r'([.!?])\s*([A-Z])',         r'\1 \2', 0),
    ]

    for pattern, repl, flags in rules:
        text = re.sub(pattern, repl, text, flags=flags)

    # per-line trailing whitespace
    text = '\n'.join(line.rstrip() for line in text.split('\n'))
    text = text.strip()
    # final clamp on blank lines
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text


def build_document(chunks: list, file_info: dict) -> str:
    """Assemble all processed chunks into the final KB document."""
    brand = os.environ.get('BRAND_NAME', 'Support')
    header = (
        f"{brand.upper()} MOBILE APP - CUSTOMER SUPPORT KNOWLEDGE BASE\n\n"
        f"Source Document: {file_info['filename']}\n"
        f"Processed Date:  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
        f"Processing Started: {file_info['start_time']}\n\n"
        + "=" * 80 + "\n\n"
    )

    body = ("\n\n" + "=" * 80 + "\n\n").join(chunks)

    footer = (
        "\n\n" + "=" * 80 + "\n\n"
        "END OF KNOWLEDGE BASE\n"
        f"Total Sections: {len(chunks)}\n"
        "Document Version: 1.0\n"
        "Generated for: Customer Support Chatbot\n"
    )

    return header + body + footer
