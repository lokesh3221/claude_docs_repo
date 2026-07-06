# Re-exports constants so `import config` continues to work across the codebase.
from constants import *  # noqa: F401, F403


def refresh():
    """Re-sync all values from constants after recompute()."""
    import constants
    g = globals()
    for name in dir(constants):
        if not name.startswith('__'):
            g[name] = getattr(constants, name)
