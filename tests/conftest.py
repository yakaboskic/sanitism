"""Fixtures shared by the test modules."""

from __future__ import annotations

import pytest

from sanitism import dapper as dp


@pytest.fixture
def no_dapper(monkeypatch):
    """DAPPER as if it were not installed; the caches are cleared on both sides."""
    calls = []

    def clear():
        for fn in (dp.module, dp._identity, dp._linter):
            fn.cache_clear()

    clear()
    monkeypatch.setattr(dp, "MODULE", "sanitism_test_no_such_dapper")
    real = dp.module

    def counting():
        calls.append(1)
        return real()

    monkeypatch.setattr(dp, "module", counting)
    yield calls
    monkeypatch.undo()
    clear()
