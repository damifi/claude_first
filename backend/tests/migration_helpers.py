import importlib
from collections.abc import Callable
from typing import Any


def resolve_run_migrations() -> Callable[[Any], None]:
    """`run_migrations` lives in `backend.db` or a `backend.migrations` helper (task notes)."""
    for module_name in ("backend.db", "backend.migrations"):
        module = importlib.import_module(module_name)
        func = getattr(module, "run_migrations", None)
        if func is not None:
            return func  # type: ignore[no-any-return]
    raise ImportError("run_migrations not found in backend.db or backend.migrations")
