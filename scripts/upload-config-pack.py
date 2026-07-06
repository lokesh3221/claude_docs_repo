#!/usr/bin/env python3
"""Upload customers/{id}/ config pack to the deployment S3 config bucket."""

from __future__ import annotations

import argparse
import os
from pathlib import Path

import boto3

ROOT = Path(__file__).resolve().parents[1]


def upload_directory(client, bucket: str, local_dir: Path, prefix: str) -> int:
    count = 0
    for path in local_dir.rglob("*"):
        if path.is_file():
            key = f"{prefix}/{path.relative_to(local_dir).as_posix()}"
            client.upload_file(str(path), bucket, key)
            print(f"  uploaded s3://{bucket}/{key}")
            count += 1
    return count


def main() -> None:
    parser = argparse.ArgumentParser(description="Upload customer config pack to S3")
    parser.add_argument("customer_id", help="Customer folder name under customers/")
    parser.add_argument("--bucket", required=True, help="S3 config bucket name")
    parser.add_argument("--region", default=os.environ.get("AWS_REGION", "ap-south-1"))
    args = parser.parse_args()

    local_dir = ROOT / "customers" / args.customer_id
    if not local_dir.is_dir():
        raise SystemExit(f"Customer config not found: {local_dir}")

    client = boto3.client("s3", region_name=args.region)
    prefix = f"customers/{args.customer_id}"
    print(f"Uploading {local_dir} -> s3://{args.bucket}/{prefix}/")
    count = upload_directory(client, args.bucket, local_dir, prefix)
    print(f"Done — {count} files uploaded.")


if __name__ == "__main__":
    main()
