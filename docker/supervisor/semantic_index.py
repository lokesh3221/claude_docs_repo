from __future__ import annotations

import json
import logging
import os
from pathlib import Path

import boto3
import numpy as np
import yaml
from botocore.exceptions import ClientError

logger = logging.getLogger(__name__)

APP_CONTEXT_PATH = Path(__file__).resolve().parents[2] / "app_context.yaml"
BUCKET = os.environ.get("S3_BUCKET_NAME", "")
S3_CONFIG_KEY = os.environ.get("S3_CONFIG_KEY", "config/app_context.yaml")
_REGION = os.environ.get("AWS_REGION", "ap-south-1")
_KB_ID = os.environ.get("KNOWLEDGE_BASE_ID", "").strip()
_EMBED_MODEL = os.environ.get("BEDROCK_EMBED_MODEL_ID", "amazon.titan-embed-text-v2:0")
_EMBED_DIM = int(os.environ.get("BEDROCK_EMBED_DIM", "512"))


def bedrock_client():
    return boto3.client("bedrock-runtime", region_name=_REGION)


def _agent_runtime_client():
    return boto3.client("bedrock-agent-runtime", region_name=_REGION)


def _s3():
    return boto3.client("s3", region_name=_REGION)


def load_services_from_context() -> tuple[dict, dict]:
    if BUCKET:
        try:
            obj = _s3().get_object(Bucket=BUCKET, Key=S3_CONFIG_KEY)
            ctx = yaml.safe_load(obj["Body"].read().decode("utf-8")) or {}
            return ctx.get("services", {}), ctx.get("application", {})
        except ClientError as exc:
            logger.warning("S3 config read failed (%s)", exc)
    if APP_CONTEXT_PATH.is_file():
        ctx = yaml.safe_load(APP_CONTEXT_PATH.read_text(encoding="utf-8")) or {}
        return ctx.get("services", {}), ctx.get("application", {})
    return {}, {}


def embed_text(text: str, client) -> np.ndarray:
    body = json.dumps({"inputText": text, "dimensions": _EMBED_DIM, "normalize": True})
    resp = client.invoke_model(
        modelId=_EMBED_MODEL,
        body=body,
        contentType="application/json",
        accept="application/json",
    )
    vec = np.array(json.loads(resp["body"].read())["embedding"], dtype=np.float32)
    norm = np.linalg.norm(vec)
    if norm > 0:
        vec /= norm
    return vec


def _format_extra(key: str, val: object) -> str | None:
    if val is None or val == [] or val == {}:
        return None
    if isinstance(val, list):
        bits = [str(x).strip() for x in val if str(x).strip()]
        if not bits:
            return None
        return f"{key}: " + "; ".join(bits)
    if isinstance(val, dict):
        return f"{key}: " + json.dumps(val, sort_keys=True)
    return f"{key}: {val}"


def component_embed_text(name: str, svc: dict) -> str:
    parts = [f"Component: {name}"]
    if svc.get("type"):
        parts.append(f"Type: {svc['type']}")
    if svc.get("description"):
        parts.append(f"Description: {svc['description']}")
    if svc.get("failure_modes"):
        parts.append("Failure modes: " + "; ".join(svc["failure_modes"]))
    if svc.get("dependencies"):
        parts.append("Depends on: " + ", ".join(svc["dependencies"]))
    for key in ("modules", "components", "functions", "classes", "packages"):
        line = _format_extra(key, svc.get(key))
        if line:
            parts.append(line)
    return " | ".join(parts)


def _component_from_chunk(text: str, services: dict) -> str | None:
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("Component:"):
            name = stripped.split(":", 1)[1].strip().split("|")[0].strip()
            if name in services:
                return name
    for name in services:
        if name in text:
            return name
    return None


def _kb_similarity_search(
    query: str,
    services: dict,
    top_k: int,
) -> list[tuple[str, float]]:
    resp = _agent_runtime_client().retrieve(
        knowledgeBaseId=_KB_ID,
        retrievalQuery={"text": query},
        retrievalConfiguration={
            "vectorSearchConfiguration": {
                "numberOfResults": max(top_k * 3, top_k),
            }
        },
    )

    by_name: dict[str, float] = {}
    for hit in resp.get("retrievalResults", []):
        text = hit.get("content", {}).get("text", "")
        score = float(hit.get("score", 0.0))
        name = _component_from_chunk(text, services)
        if name and (name not in by_name or score > by_name[name]):
            by_name[name] = score

    ranked = sorted(by_name.items(), key=lambda x: x[1], reverse=True)[:top_k]
    print(
        f"[SemanticIndex] KB retrieve '{query[:60]}': "
        f"{len(ranked)} components matched (kb={_KB_ID[:12]}…)",
        flush=True,
    )
    return ranked


def _embedding_similarity_search(
    query: str,
    services: dict,
    client,
    top_k: int,
) -> list[tuple[str, float]]:
    names = list(services.keys())
    if not names:
        return []

    q_vec = embed_text(query, client)
    scored: list[tuple[str, float]] = []
    for name in names:
        vec = embed_text(component_embed_text(name, services[name]), client)
        scored.append((name, float(np.dot(q_vec, vec))))

    ranked = sorted(scored, key=lambda x: x[1], reverse=True)[:top_k]
    print(
        f"[SemanticIndex] embedding search '{query[:60]}': "
        f"{len(ranked)} components matched (local fallback)",
        flush=True,
    )
    return ranked


def similarity_search(
    query: str,
    services: dict,
    client,
    top_k: int,
) -> list[tuple[str, float]]:
    if _KB_ID:
        try:
            return _kb_similarity_search(query, services, top_k)
        except Exception as exc:
            logger.exception("KB Retrieve failed, falling back to embeddings: %s", exc)

    return _embedding_similarity_search(query, services, client, top_k)
