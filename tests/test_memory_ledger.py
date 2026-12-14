import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from unified_field_ledger import Ledger
from memory_ledger import MemoryLedger


class MemoryLedgerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ledger = Ledger(Path(self.tmp.name) / "memory.sqlite3")
        self.memory = MemoryLedger(self.ledger)

    def tearDown(self):
        self.tmp.cleanup()

    def test_records_typed_memory_and_reads_it_back(self):
        event = self.memory.record(memory_id="mem-1", kind="episodic", content="Build started", source_ref="run:local-1", confidence=1.0)
        rows = self.memory.records(kind="episodic")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["event_id"], event["event_id"])
        self.assertTrue(self.memory.verify()["ok"])

    def test_revision_is_append_only_and_supersedes_old_event(self):
        first = self.memory.record(memory_id="mem-1", kind="semantic", content="Old claim", source_ref="ledger:event-0")
        second = self.memory.record(memory_id="mem-1", kind="semantic", content="Corrected claim", source_ref="ledger:event-1", supersedes=first["event_id"])
        self.assertEqual(len(self.ledger.list_events()), 2)
        active = self.memory.records()
        self.assertEqual(len(active), 1)
        self.assertEqual(active[0]["event_id"], second["event_id"])

    def test_rejects_invalid_kind_confidence_and_unknown_supersedes(self):
        for kwargs in (
            dict(memory_id="m", kind="unknown", content="x", source_ref="s"),
            dict(memory_id="m", kind="semantic", content="x", source_ref="s", confidence=1.1),
            dict(memory_id="m", kind="semantic", content="x", source_ref="s", supersedes="missing"),
        ):
            with self.assertRaises(ValueError):
                self.memory.record(**kwargs)
        self.assertEqual(self.ledger.list_events(), [])

    def test_existing_memory_requires_explicit_current_revision(self):
        first = self.memory.record(memory_id="m", kind="semantic", content="First", source_ref="src:1")
        with self.assertRaisesRegex(ValueError, "explicit supersedes"):
            self.memory.record(memory_id="m", kind="semantic", content="Silent replacement", source_ref="src:2")
        second = self.memory.record(memory_id="m", kind="semantic", content="Second", source_ref="src:2", supersedes=first["event_id"])
        with self.assertRaisesRegex(ValueError, "current active revision"):
            self.memory.record(memory_id="m", kind="semantic", content="Fork", source_ref="src:3", supersedes=first["event_id"])
        self.assertEqual(self.memory.records()[0]["event_id"], second["event_id"])

    def test_rejects_oversized_and_blank_content(self):
        with self.assertRaises(ValueError):
            self.memory.record(memory_id="m", kind="episodic", content=" ", source_ref="source")
        with self.assertRaises(ValueError):
            self.memory.record(memory_id="m", kind="episodic", content="x" * 16001, source_ref="source")

    def test_export_preserves_underlying_ledger_format(self):
        self.memory.record(memory_id="m", kind="procedural", content="Run tests", source_ref="commit:abc")
        output = Path(self.tmp.name) / "export.json"
        self.assertEqual(self.memory.export_json(str(output)), 1)
        self.assertIn("heavenzfire-unified-field-ledger", output.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
