from __future__ import annotations

from .cloudtrail import analyze_cloudtrail
from .cloudwatch import analyze_cloudwatch
from .metadata import analyze_service_metadata
from .vpcflow import analyze_vpc_flow_logs

_HANDLERS = [
    analyze_service_metadata,
    analyze_cloudtrail,
    analyze_cloudwatch,
    analyze_vpc_flow_logs,
]

def subagent_handlers() -> list:
    return list(_HANDLERS)
