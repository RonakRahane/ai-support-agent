"""Split modules each import the helpers they call, so a patch must reach every sibling module that holds the name."""

from __future__ import annotations

import contextlib
import importlib
import pkgutil
from types import ModuleType
from unittest.mock import patch


def _holders(module: ModuleType, name: str) -> list[ModuleType]:
    package = importlib.import_module(module.__name__.rpartition(".")[0])
    siblings = [
        importlib.import_module(f"{package.__name__}.{info.name}")
        for info in pkgutil.iter_modules(package.__path__)
    ]
    holders = [module] + [m for m in siblings if m is not module and hasattr(m, name)]
    holders = [m for m in holders if hasattr(m, name)]
    assert holders, f"no module beside {module.__name__} has {name!r}"
    return holders


def set_everywhere(monkeypatch, module: ModuleType, name: str, value) -> None:
    """monkeypatch.setattr(module, name, value), and the same in every sibling module that holds `name`."""
    for holder in _holders(module, name):
        monkeypatch.setattr(holder, name, value)


@contextlib.contextmanager
def patched_everywhere(module: ModuleType, name: str, *args, **kwargs):
    """patch.object(module, name, ...), with the one mock installed in every sibling module that holds `name`."""
    first, *rest = _holders(module, name)
    with contextlib.ExitStack() as stack:
        mock = stack.enter_context(patch.object(first, name, *args, **kwargs))
        for holder in rest:
            stack.enter_context(patch.object(holder, name, mock))
        yield mock
