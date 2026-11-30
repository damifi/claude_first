"""Hook tests never call GitHub or fetch: the merge policy's lookups are replaced here.
Tests that need a lookup pass their own fake or patch `merge_policy._run`."""

from pathlib import Path

import merge_policy
import pytest


def _no_network(*_args: object) -> object:
    raise AssertionError("hook test tried a real GitHub/git lookup")


@pytest.fixture(autouse=True)
def offline_merge_policy(monkeypatch: pytest.MonkeyPatch) -> None:
    def not_armed(_branch: str, _cwd: Path) -> bool:
        return False

    monkeypatch.setattr(merge_policy, "auto_merge_armed", not_armed)
    monkeypatch.setattr(merge_policy, "load_pull_request", _no_network)
    monkeypatch.setattr(merge_policy, "task_on_main", _no_network)
