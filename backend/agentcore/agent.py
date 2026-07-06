#!/usr/bin/env python3

from utils.runtime_config import load_runtime_config

load_runtime_config()

from support_agent import get_agent, handle_query

__all__ = ["get_agent", "handle_query"]
