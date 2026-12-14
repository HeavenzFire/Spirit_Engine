#!/usr/bin/env python3
"""Typed, append-only memory records layered on Spirit Engine's event ledger.

This is a projection/validation adapter, not a second persistence engine.
The authoritative SQLite store and hash chain remain scripts.unified_field_ledger.Ledger.
"""
from __future__ import annotations

import re
from typing import Any

from unified_field_ledger import Ledger

SCHEMA = "heavenzfire.memory-record.v1"
KINDS = {"episodic", "semantic", "procedural"}
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
MAX_CONTENT_CHARS = 16_000
MAX_SOURCE_CHARS = 2_000


def _text(value: Any, field: str, limit: int) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValueError(f"{field} must be a non-empty string of at most {limit} characters")
    return value.strip()


def _identifier(value: Any, field: str) -> str:
    value = _text(value, field, 128)
    if not ID_RE.fullmatch(value):
        raise ValueError(f"{field} has invalid characters")
    return value


class MemoryLedger:
    """Memory API over the existing append-only SQLite event ledger."""

    def __init__(self, ledger: Ledger):
        if not isinstance(ledger, Ledger):
            raise TypeError("ledger must be an existing unified_field_ledger.Ledger")
        self.ledger = ledger

    def record(self, *, memory_id: str, kind: str, content: str,
               source_ref: str, confidence: float | None = None,
               supersedes: str | None = None) -> dict[str, Any]:
        memory_id = _identifier(memory_id, "memory_id")
        if kind not in KINDS:
            raise ValueError("kind must be episodic, semantic, or procedural")
        content = _text(content, "content", MAX_CONTENT_CHARS)
        source_ref = _text(source_ref, "source_ref", MAX_SOURCE_CHARS)
        if confidence is not None and (isinstance(confidence, bool) or
                not isinstance(confidence, (int, float)) or not 0 <= confidence <= 1):
            raise ValueError("confidence must be a number between 0 and 1")
        history = [e for e in self.ledger.list_events()
                   if e["kind"] == "memory.recorded"
                   and e["payload"].get("schema") == SCHEMA
                   and e["payload"].get("memory_id") == memory_id]
        if history and supersedes is None:
            raise ValueError("an existing memory_id requires an explicit supersedes reference")
        if not history and supersedes is not None:
            raise ValueError("a new memory_id cannot supersede another record")
        if supersedes is not None:
            supersedes = _identifier(supersedes, "supersedes")
            target = next((e for e in history if e["event_id"] == supersedes), None)
            if target is None:
                raise ValueError("supersedes must reference the same memory_id")
            if any(e["payload"].get("supersedes") == supersedes for e in history):
                raise ValueError("supersedes must reference the current active revision")
        payload = {
            "schema": SCHEMA,
            "memory_id": memory_id,
            "kind": kind,
            "content": content,
            "source_ref": source_ref,
            "confidence": confidence,
            "supersedes": supersedes,
        }
        return self.ledger.append("memory.recorded", payload)

    def records(self, *, kind: str | None = None) -> list[dict[str, Any]]:
        if kind is not None and kind not in KINDS:
            raise ValueError("kind must be episodic, semantic, or procedural")
        latest: dict[str, dict[str, Any]] = {}
        superseded: set[str] = set()
        for event in self.ledger.list_events():
            if event["kind"] != "memory.recorded":
                continue
            p = event["payload"]
            if p.get("schema") != SCHEMA:
                continue
            if p.get("supersedes"):
                superseded.add(p["supersedes"])
            latest[p["memory_id"]] = event
        active = [event for event in latest.values() if event["event_id"] not in superseded]
        if kind is not None:
            active = [event for event in active if event["payload"]["kind"] == kind]
        return sorted(active, key=lambda event: (event["created_at"], event["seq"]))

    def verify(self) -> dict[str, Any]:
        result = self.ledger.verify()
        malformed = []
        for event in self.ledger.list_events():
            if event["kind"] != "memory.recorded":
                continue
            p = event["payload"]
            if p.get("schema") != SCHEMA or p.get("kind") not in KINDS or not isinstance(p.get("memory_id"), str):
                malformed.append({"seq": event["seq"], "reason": "memory_schema_invalid"})
        result["memory_schema_failures"] = malformed
        result["ok"] = result["ok"] and not malformed
        return result

    def export_json(self, output: str) -> int:
        """Export the underlying complete event history, including non-memory events."""
        return self.ledger.export_json(output)
