from __future__ import annotations

from collections import defaultdict
from typing import Any

class ComponentDependencyGraph:

    def __init__(self, services: dict[str, dict[str, Any]]) -> None:
        self._services = services
        self._forward: dict[str, list[str]] = {
            name: list(svc.get("dependencies") or []) for name, svc in services.items()
        }
        reverse: dict[str, list[str]] = defaultdict(list)
        for name, svc in services.items():
            for dep in svc.get("dependencies") or []:
                reverse[dep].append(name)
        self._reverse = dict(reverse)

    def direct_dependencies(self, name: str) -> list[str]:
        return list(self._forward.get(name, []))

    def direct_dependents(self, name: str) -> list[str]:
        return list(self._reverse.get(name, []))

    def upstream_transitive(self, start: str) -> list[str]:
        if start not in self._services and start not in self._forward:
            return []
        result: list[str] = []
        expanded: set[str] = {start}

        def walk(n: str) -> None:
            for dep in self._forward.get(n, []):
                if dep in expanded:
                    continue
                expanded.add(dep)
                result.append(dep)
                walk(dep)

        walk(start)
        return result

    def downstream_transitive(self, start: str) -> list[str]:
        if start not in self._services and start not in self._reverse:
            return []
        result: list[str] = []
        expanded: set[str] = {start}

        def walk(n: str) -> None:
            for dep in self._reverse.get(n, []):
                if dep in expanded:
                    continue
                expanded.add(dep)
                result.append(dep)
                walk(dep)

        walk(start)
        return result

    def potentially_impacted(self, start: str) -> list[str]:
        seen: set[str] = set()
        ordered: list[str] = []
        for n in [start, *self.upstream_transitive(start), *self.downstream_transitive(start)]:
            if n not in seen:
                seen.add(n)
                ordered.append(n)
        return ordered

    def node_detail(self, name: str) -> dict[str, Any]:
        svc = self._services.get(name)
        if not svc:
            return {"service": name, "type": "unknown", "failure_modes": [], "log_group": None}
        return {
            "service": name,
            "type": svc.get("type", "unknown"),
            "failure_modes": list(svc.get("failure_modes") or []),
            "log_group": svc.get("log_group"),
        }
