"""Tests for watchers/base_watcher.py — the perception layer contract.

All seven watchers inherit from this class, so its two guarantees matter:
the Needs_Action folder always exists, and one failing poll never kills the
loop. A watcher that dies silently is worse than one that never ran.
"""

from __future__ import annotations

from pathlib import Path

import pytest

import base_watcher as bw
from base_watcher import BaseWatcher


class StopLoop(Exception):
    """Raised from a patched sleep() to break out of run()'s infinite loop."""


@pytest.fixture
def break_loop_after(monkeypatch):
    """Let run() complete N cycles, then break out via a patched sleep()."""
    def _install(n: int) -> list[float]:
        calls: list[float] = []

        def fake_sleep(seconds):
            calls.append(seconds)
            if len(calls) >= n:
                raise StopLoop
        monkeypatch.setattr(bw.time, "sleep", fake_sleep)
        return calls
    return _install


class FakeWatcher(BaseWatcher):
    """Minimal concrete watcher: yields whatever it is told to."""

    def __init__(self, vault_path, check_interval=60, batches=None, raises=None):
        super().__init__(vault_path, check_interval)
        self.batches = list(batches or [])
        self.raises = raises or {}
        self.cycle = 0
        self.created: list[Path] = []

    def check_for_updates(self):
        exc = self.raises.get(self.cycle)
        self.cycle += 1
        if exc:
            raise exc
        idx = self.cycle - 1
        return self.batches[idx] if idx < len(self.batches) else []

    def create_action_file(self, item):
        p = self.needs_action / f"{item}.md"
        p.write_text(f"# {item}\n", encoding="utf-8")
        self.created.append(p)
        return p


# ---------------------------------------------------------------------------
# The abstract contract
# ---------------------------------------------------------------------------

def test_base_watcher_cannot_be_instantiated_directly(vault):
    with pytest.raises(TypeError):
        BaseWatcher(str(vault))


def test_a_subclass_missing_an_abstract_method_cannot_be_instantiated(vault):
    class Incomplete(BaseWatcher):
        def check_for_updates(self):
            return []
        # create_action_file deliberately not implemented

    with pytest.raises(TypeError):
        Incomplete(str(vault))


# ---------------------------------------------------------------------------
# Initialisation
# ---------------------------------------------------------------------------

def test_init_creates_the_needs_action_folder(vault):
    target = vault / "Needs_Action"
    assert not target.exists()

    w = FakeWatcher(str(vault))

    assert target.is_dir()
    assert w.needs_action == target


def test_init_is_idempotent_when_the_folder_already_exists(vault):
    (vault / "Needs_Action").mkdir()
    keeper = vault / "Needs_Action" / "existing.md"
    keeper.write_text("keep me", encoding="utf-8")

    FakeWatcher(str(vault))

    assert keeper.read_text(encoding="utf-8") == "keep me"


def test_logger_is_named_after_the_concrete_subclass(vault):
    w = FakeWatcher(str(vault))
    assert w.logger.name == "FakeWatcher"


def test_check_interval_is_stored(vault):
    assert FakeWatcher(str(vault), check_interval=15).check_interval == 15


# ---------------------------------------------------------------------------
# The polling loop
# ---------------------------------------------------------------------------

def test_run_creates_an_action_file_for_every_item(vault, break_loop_after):
    break_loop_after(1)
    w = FakeWatcher(str(vault), batches=[["alpha", "beta"]])

    with pytest.raises(StopLoop):
        w.run()

    assert [p.name for p in w.created] == ["alpha.md", "beta.md"]
    assert (vault / "Needs_Action" / "alpha.md").exists()


def test_run_sleeps_for_the_configured_interval(vault, break_loop_after):
    calls = break_loop_after(2)
    w = FakeWatcher(str(vault), check_interval=42)

    with pytest.raises(StopLoop):
        w.run()

    assert calls == [42, 42]


def test_a_failing_poll_does_not_kill_the_loop(vault, break_loop_after):
    """The resilience guarantee: cycle 0 raises, cycle 1 must still run."""
    break_loop_after(2)
    w = FakeWatcher(
        str(vault),
        batches=[[], ["recovered"]],
        raises={0: ConnectionError("gmail unreachable")},
    )

    with pytest.raises(StopLoop):
        w.run()

    assert w.cycle == 2, "the watcher must poll again after a failure"
    assert [p.name for p in w.created] == ["recovered.md"]


def test_a_failing_item_write_is_also_contained(vault, break_loop_after):
    """An exception from create_action_file must not escape the loop either."""
    break_loop_after(2)

    class Exploding(FakeWatcher):
        def create_action_file(self, item):
            if item == "bad":
                raise OSError("disk full")
            return super().create_action_file(item)

    w = Exploding(str(vault), batches=[["bad"], ["good"]])

    with pytest.raises(StopLoop):
        w.run()

    assert w.cycle == 2
    assert [p.name for p in w.created] == ["good.md"]


def test_an_empty_poll_is_a_no_op(vault, break_loop_after):
    break_loop_after(1)
    w = FakeWatcher(str(vault), batches=[[]])

    with pytest.raises(StopLoop):
        w.run()

    assert w.created == []
    assert list((vault / "Needs_Action").iterdir()) == []
