import os
import time
from typing import Any, Dict

import boto3

from utils.timing import ms_since

RAG_MAX_RETRIES = 2

REGION = os.environ["AWS_REGION"]
KNOWLEDGE_BASE_ID = os.environ["KNOWLEDGE_BASE_ID"]
KB_NUM_RESULTS = int(os.environ["KB_NUM_RESULTS"])

_bedrock_agent_runtime = boto3.client("bedrock-agent-runtime", region_name=REGION)


def kb_search(query: str) -> Dict[str, Any]:
    t_total = time.perf_counter()
    last_exc = None
    for attempt in range(RAG_MAX_RETRIES):
        try:
            t_kb = time.perf_counter()
            resp = _bedrock_agent_runtime.retrieve(
                knowledgeBaseId=KNOWLEDGE_BASE_ID,
                retrievalQuery={"text": query},
                retrievalConfiguration={
                    "vectorSearchConfiguration": {
                        "numberOfResults": KB_NUM_RESULTS,
                    }
                },
            )
            print(f"[RAG] KB retrieve {ms_since(t_kb)}", flush=True)

            results = resp.get("retrievalResults") or []
            if not results:
                return {"found": False, "context": None}

            relevant = []
            for r in results:
                score = r.get("score", 0) or 0
                content = r.get("content", {})
                text = content.get("text", "").strip()
                if text:
                    relevant.append({"text": text, "score": round(float(score), 4)})

            if not relevant:
                return {"found": False, "context": None}

            context = "\n\n---\n\n".join(r["text"] for r in relevant)
            print(
                f"[RAG] {len(relevant)} chunks | top={relevant[0]['score']} | total {ms_since(t_total)}",
                flush=True,
            )
            return {
                "found": True,
                "context": context,
                "num_results": len(relevant),
                "top_score": relevant[0]["score"],
            }

        except Exception as exc:
            last_exc = exc
            print(f"[RAG] Error attempt {attempt+1}: {exc}", flush=True)
            if attempt < RAG_MAX_RETRIES - 1:
                time.sleep(1)

    print(f"[RAG] All retries failed: {last_exc}", flush=True)
    return {"found": False, "context": None, "error": str(last_exc)}
