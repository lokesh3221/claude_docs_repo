from __future__ import annotations

import logging
import os

from strands import tool

from .dependency_graph import ComponentDependencyGraph
from .semantic_index import bedrock_client, load_services_from_context, similarity_search

logger = logging.getLogger(__name__)

_TOP_K = int(os.environ.get("RCA_TOP_K", "3"))

@tool
def diagnose(query: str) -> str:
    print(f"\n[Diagnose] query={query!r}", flush=True)
    try:
        services, app_info = load_services_from_context()
        if not services:
            print("[Diagnose] no services in context (S3 or local file)", flush=True)
            return (
                "No services defined in app context. "
                "Upload config/app_context.yaml to the config bucket and wait for "
                "Knowledge Base ingestion to complete."
            )

        print(f"[Diagnose] indexed components: {len(services)} | top_k={_TOP_K}", flush=True)

        graph = ComponentDependencyGraph(services)
        client = bedrock_client()

        lines = [
            f"Application: {app_info.get('name', 'unknown')} — {app_info.get('description', '')}",
            f"Region: {app_info.get('region', '')} | Components indexed: {len(services)}",
            "",
        ]

        matches = similarity_search(query, services, client, top_k=_TOP_K)
        if not matches:
            print("[Diagnose] no similarity matches", flush=True)
            return "\n".join(lines) + "\nNo components matched."

        print(
            "[Diagnose] matches: "
            + ", ".join(f"{name}({score:.3f})" for name, score in matches),
            flush=True,
        )

        lines.append(
            f"=== Semantic matches for: {query!r} (top {len(matches)} by cosine similarity) ===\n"
        )

        printed_upstream: set[str] = set()
        printed_downstream: set[str] = set()

        for svc_name, score in matches:
            svc = services.get(svc_name, {})
            log_group = svc.get("log_group") or "(none)"
            print(
                f"[Diagnose]   ▶ {svc_name} type={svc.get('type','?')} "
                f"score={score:.3f} log_group={log_group}",
                flush=True,
            )
            lines.append(f"▶ [{svc.get('type', '?')}] {svc_name}  (similarity: {score:.3f})")
            lines.append(f"  {svc.get('description', '')}")
            if svc.get("log_group"):
                lines.append(f"  Log group: {svc['log_group']}")
            if svc.get("failure_modes"):
                lines.append("  Failure modes:")
                for fm in svc["failure_modes"]:
                    lines.append(f"    ! {fm}")

            direct_dep = graph.direct_dependencies(svc_name)
            direct_rev = graph.direct_dependents(svc_name)
            lines.append(
                f"  Direct dependencies: {', '.join(direct_dep) if direct_dep else '(none)'}"
            )
            lines.append(
                f"  Direct dependents:   {', '.join(direct_rev) if direct_rev else '(none)'}"
            )

            upstream = graph.upstream_transitive(svc_name)
            downstream = graph.downstream_transitive(svc_name)
            impacted = graph.potentially_impacted(svc_name)

            if not upstream:
                lines.append("  Upstream impact: none — no dependencies in context.")
            else:
                new_up = [graph.node_detail(n) for n in upstream if n not in printed_upstream]
                if new_up:
                    lines.append("  Upstream impact (components that could affect this one):")
                    for dep in new_up:
                        printed_upstream.add(dep["service"])
                        lines.append(f"    ← [{dep['type']}] {dep['service']}")
                        for fm in dep.get("failure_modes") or []:
                            lines.append(f"         ! {fm}")
                        if dep.get("log_group"):
                            lines.append(f"         log: {dep['log_group']}")
                else:
                    lines.append(
                        "  Upstream impact: (same upstream components already listed for a prior match.)"
                    )

            new_down = [s for s in downstream if s not in printed_downstream]
            if new_down:
                lines.append(
                    "  Downstream impact (components that could be affected): "
                    f"{', '.join(sorted(set(new_down)))}"
                )
                printed_downstream.update(new_down)
            else:
                lines.append("  Downstream impact: no dependent components in graph.")

            extra_impact = [n for n in impacted if n != svc_name]
            if extra_impact:
                lines.append(
                    "  Potentially impacted (matched component + transitive up/down): "
                    f"{', '.join(extra_impact)}"
                )

            lines.append("")

        return "\n".join(lines)

    except Exception as exc:
        logger.exception("diagnose() failed")
        print(f"[Diagnose] FAILED: {type(exc).__name__}: {exc}", flush=True)
        return f"Error during diagnosis: {exc}"
