from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict

import constants
import config


def _load_deploy_env(customer_id: str) -> Dict[str, str]:
    """Load customers/{id}/deploy.env key=value pairs."""
    env_path = Path(__file__).resolve().parents[1] / "customers" / customer_id / "deploy.env"
    if not env_path.is_file():
        return {}
    result: Dict[str, str] = {}
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" in line:
            key, _, value = line.partition("=")
            result[key.strip()] = value.strip().strip('"').strip("'")
    return result


def _load_customer_pack(customer_id: str) -> None:
    """Load session_fields.json and features.yaml from customers/{id}/ into constants."""
    if not customer_id:
        return
    base = Path(__file__).resolve().parents[1] / "customers" / customer_id
    session_path = base / "session_fields.json"
    if session_path.is_file():
        constants.SESSION_FIELDS_JSON = session_path.read_text(encoding="utf-8").strip()
        config.SESSION_FIELDS_JSON = constants.SESSION_FIELDS_JSON
    features_path = base / "features.yaml"
    if features_path.is_file():
        try:
            import yaml

            data = yaml.safe_load(features_path.read_text(encoding="utf-8")) or {}
            constants.FEATURE_FLAGS_JSON = json.dumps(data)
            config.FEATURE_FLAGS_JSON = constants.FEATURE_FLAGS_JSON
        except Exception:
            pass


def apply_context_overrides(app) -> None:
    """Push CDK context values into constants so a single -c flag controls everything."""
    import aws_cdk as cdk

    customer_id = app.node.try_get_context("customerId") or os.environ.get("CDK_CUSTOMER_ID", "")
    customers_block = app.node.try_get_context("customers") or {}
    if customer_id and isinstance(customers_block, dict):
        customer_cfg = customers_block.get(customer_id, {})
        if isinstance(customer_cfg, dict):
            for ctx_key, value in customer_cfg.items():
                if value is not None and str(value).strip():
                    app.node.set_context(ctx_key, value)

    if customer_id:
        deploy_env = _load_deploy_env(customer_id)
        env_to_ctx = {
            "CDK_PREFIX": "prefix",
            "CDK_APP_NAME": "appName",
            "CDK_BRAND": "brand",
            "CDK_BRAND_DOMAIN": "brandDomain",
            "CDK_STAGE": "stage",
            "CDK_CUSTOMER_ID": "customerId",
            "CDK_CRM_TYPE": "crmType",
            "CDK_PROFILE_TYPE": "profileType",
            "CDK_GEO_ALLOWLIST": "geoAllowlist",
            "CDK_CORS_ORIGIN": "corsAllowOrigin",
            "CDK_APP_TITLE": "appTitle",
            "CDK_FOOTER_TEXT": "footerText",
        }
        for env_key, ctx_key in env_to_ctx.items():
            if deploy_env.get(env_key) and not app.node.try_get_context(ctx_key):
                app.node.set_context(ctx_key, deploy_env[env_key])

    overrides = {
        "prefix": "STACK_PHYSICAL_PREFIX",
        "appName": "APP_NAME",
        "brand": "BRAND_NAME",
        "brandDomain": "BRAND_DOMAIN",
        "stage": "DEPLOY_ENV",
        "customerId": "CUSTOMER_ID",
        "crmType": "CRM_TYPE",
        "profileType": "PROFILE_TYPE",
        "geoAllowlist": "GEO_ALLOWLIST",
        "corsAllowOrigin": "CORS_ALLOW_ORIGIN",
        "appTitle": "APP_TITLE",
        "footerText": "FOOTER_TEXT",
    }
    for ctx_key, const_attr in overrides.items():
        value = app.node.try_get_context(ctx_key)
        if value is not None and str(value).strip():
            setattr(config, const_attr, value)
            setattr(constants, const_attr, value)

    resolved_customer = (
        app.node.try_get_context("customerId")
        or constants.CUSTOMER_ID
        or ""
    )
    if resolved_customer:
        _load_customer_pack(str(resolved_customer))

    constants.recompute()
    config.refresh()


def resolve_stage(app) -> str:
    """Single source for stack name suffix and API Gateway stage."""
    return (
        app.node.try_get_context("stage")
        or os.environ.get("CDK_STAGE")
        or constants.DEPLOY_ENV
        or "Dev"
    )
