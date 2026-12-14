#!/usr/bin/env python3
"""Лр2, п. 3 — програмне вивантаження файлів (CSV, JSON, PNG) на S3 засобами boto3.

Облікові дані: на EC2 — IAM-роль інстансу (рекомендовано), локально — профіль AWS CLI.
Приклад:
    export LAB_BUCKET=<ім'я бакета>
    python3 s3_upload.py data/nbu_rates_2022_long.csv data/nbu_rates_2022_wide.csv --prefix lab2/csv
"""
from __future__ import annotations

import argparse
import mimetypes
import os
import sys
from pathlib import Path

import boto3
from botocore.exceptions import ClientError, NoCredentialsError

DEFAULT_REGION = os.environ.get("AWS_REGION", os.environ.get("AWS_DEFAULT_REGION", "us-east-1"))


def upload_files(paths: list[str], bucket: str, prefix: str, region: str = DEFAULT_REGION) -> int:
    s3 = boto3.client("s3", region_name=region)
    failures = 0
    for name in paths:
        path = Path(name)
        if not path.is_file():
            print(f"[skip] файл не знайдено: {path}", file=sys.stderr)
            failures += 1
            continue
        key = f"{prefix.strip('/')}/{path.name}" if prefix else path.name
        content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        try:
            s3.upload_file(str(path), bucket, key, ExtraArgs={"ContentType": content_type})
            head = s3.head_object(Bucket=bucket, Key=key)
            print(f"[ok] {path} → s3://{bucket}/{key} ({head['ContentLength']} B, {content_type})")
        except NoCredentialsError:
            print("[error] немає облікових даних AWS (IAM-роль інстансу або aws configure)", file=sys.stderr)
            return 2
        except ClientError as exc:
            err = exc.response.get("Error", {})
            print(f"[error] {path}: {err.get('Code')} — {err.get('Message')}", file=sys.stderr)
            failures += 1
    return 1 if failures else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Вивантаження файлів на S3")
    parser.add_argument("files", nargs="+")
    parser.add_argument("--bucket", default=os.environ.get("LAB_BUCKET"), help="ім'я бакета (або змінна LAB_BUCKET)")
    parser.add_argument("--prefix", default="lab2/csv", help="«тека» (префікс ключа) у бакеті")
    parser.add_argument("--region", default=DEFAULT_REGION)
    args = parser.parse_args()
    if not args.bucket:
        parser.error("вкажіть --bucket або змінну оточення LAB_BUCKET")
    return upload_files(args.files, args.bucket, args.prefix, args.region)


if __name__ == "__main__":
    sys.exit(main())
