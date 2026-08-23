"""Shared pytest fixtures.

The orchestrator and watcher modules are written as top-level scripts rather
than an installed package, so their directories go on sys.path here instead of
requiring a build step.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
for sub in ("orchestrator", "watchers"):
    p = str(ROOT / sub)
    if p not in sys.path:
        sys.path.insert(0, p)


@pytest.fixture
def vault(tmp_path: Path) -> Path:
    """An empty vault directory, isolated per test."""
    v = tmp_path / "AI_Employee_Vault"
    v.mkdir()
    return v
