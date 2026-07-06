import time


def ms_since(start: float) -> str:
    return f"{(time.perf_counter() - start) * 1000:.0f}ms"
