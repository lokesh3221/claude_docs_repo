
from __future__ import annotations

import json
import os
import subprocess
from types import ModuleType

def validate_bedrock_models(region: str, cfg: ModuleType) -> None:
    if os.environ.get("CDK_SKIP_BEDROCK_MODEL_CHECK", "").strip() in ("1", "true", "yes"):
        return

    want = {
        "BEDROCK_MODEL_ID": cfg.BEDROCK_MODEL_ID,
        "BEDROCK_EMBED_MODEL_ID": cfg.BEDROCK_EMBED_MODEL_ID,
    }
    available: set[str] = set()

    def _run_cli(cmd: list[str]) -> None:
        try:
            r = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=30,
            )
            if r.returncode != 0:
                raise SystemExit(
                    f"AWS CLI returned exit code {r.returncode} for command:\n"
                    f"  {' '.join(cmd)}\n"
                    f"stderr: {r.stderr.strip()}"
                )
            available.update(json.loads(r.stdout))
        except FileNotFoundError:
            raise SystemExit(
                "AWS CLI is required for Bedrock model validation. "
                "Install aws CLI or set CDK_SKIP_BEDROCK_MODEL_CHECK=1 for CI."
            ) from None
        except subprocess.TimeoutExpired:
            pass
        except json.JSONDecodeError:
            pass

    _run_cli([
        "aws", "bedrock", "list-foundation-models",
        "--region", region,
        "--query", "modelSummaries[].modelId",
        "--output", "json",
    ])

    _run_cli([
        "aws", "bedrock", "list-inference-profiles",
        "--region", region,
        "--query", "inferenceProfileSummaries[].inferenceProfileId",
        "--output", "json",
    ])

    if not available:
        return

    missing = {k: v for k, v in want.items() if v not in available}
    if missing:
        lines = [
            f"Bedrock in {region} does not list these model IDs:",
            *(f"  {k}={v}" for k, v in missing.items()),
        ]
        raise SystemExit("\n".join(lines))
