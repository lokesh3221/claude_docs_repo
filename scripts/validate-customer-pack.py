#!/usr/bin/env python3
"""Validate a customer config pack before deploy."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
REQUIRED_FILES = [
    "deploy.env",
    "taxonomy.yaml",
    "features.yaml",
    "session_fields.json",
]


def validate(customer_id: str) -> list[str]:
    errors: list[str] = []
    base = ROOT / "customers" / customer_id
    if not base.is_dir():
        return [f"Missing customer directory: {base}"]

    for name in REQUIRED_FILES:
        if not (base / name).is_file():
            errors.append(f"Missing required file: customers/{customer_id}/{name}")

    taxonomy_path = base / "taxonomy.yaml"
    if taxonomy_path.is_file():
        data = yaml.safe_load(taxonomy_path.read_text(encoding="utf-8")) or {}
        services = data.get("services")
        if not isinstance(services, dict) or not services:
            errors.append("taxonomy.yaml must contain a non-empty 'services' map")

    session_path = base / "session_fields.json"
    if session_path.is_file():
        try:
            fields = json.loads(session_path.read_text(encoding="utf-8"))
            if not isinstance(fields, list) or not fields:
                errors.append("session_fields.json must be a non-empty JSON array")
            for field in fields:
                if "key" not in field or "label" not in field:
                    errors.append("Each session field needs 'key' and 'label'")
        except json.JSONDecodeError as exc:
            errors.append(f"session_fields.json invalid JSON: {exc}")

    features_path = base / "features.yaml"
    if features_path.is_file():
        features = yaml.safe_load(features_path.read_text(encoding="utf-8")) or {}
        if "tools" not in features or "integrations" not in features:
            errors.append("features.yaml must define 'tools' and 'integrations'")

    crm_type = None
    deploy_env = base / "deploy.env"
    if deploy_env.is_file():
        for line in deploy_env.read_text(encoding="utf-8").splitlines():
            if line.strip().startswith("CDK_CRM_TYPE="):
                crm_type = line.split("=", 1)[1].strip()
                break

    if crm_type in ("external", "sprinklr") and not (base / "crm" / "external_crm_field_map.json").is_file():
        legacy = base / "crm" / "sprinklr_field_map.json"
        if not legacy.is_file():
            errors.append("External CRM requires crm/external_crm_field_map.json")

    return errors


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate customer config pack")
    parser.add_argument("customer_id", help="Customer folder name under customers/")
    args = parser.parse_args()

    errors = validate(args.customer_id)
    if errors:
        print(f"Validation FAILED for customers/{args.customer_id}/:")
        for err in errors:
            print(f"  - {err}")
        sys.exit(1)

    print(f"Validation OK for customers/{args.customer_id}/")


if __name__ == "__main__":
    main()
