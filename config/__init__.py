
from constants import *  # noqa: F401, F403

def refresh() -> None:
    import constants as _c

    g = globals()
    for name in dir(_c):
        if name.startswith("_"):
            continue
        g[name] = getattr(_c, name)
