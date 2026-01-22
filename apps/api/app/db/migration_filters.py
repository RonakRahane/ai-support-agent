"""Autogenerate must not drop raw-SQL objects the models do not declare (credit_ledger, documents.content_tsv, the HNSW index)."""

from __future__ import annotations

_DROPPABLE = frozenset({
    "table",
    "column",
    "index",
    "unique_constraint",
    "foreign_key_constraint",
})


def include_object(object_, name, type_, reflected, compare_to) -> bool:
    if reflected and compare_to is None and type_ in _DROPPABLE:
        return False
    return True
