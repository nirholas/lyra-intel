"""Pins how the indexers fingerprint content after the weak-hash review."""

import hashlib

from src.forensics.doc_mapper import DocumentationMapper
from src.notifications.alert_manager import AlertManager


def test_doc_mapper_cache_uses_sha256_for_content_hash(tmp_path):
    doc = tmp_path / "guide.md"
    doc.write_text("# Guide\n\nCalls `run()` often.\n", encoding="utf-8")
    code = tmp_path / "job.py"
    code.write_text("def run():\n    '''Run the job.'''\n", encoding="utf-8")

    mapper = DocumentationMapper()
    mapper._index_document(str(doc))
    mapper._index_code(str(code))

    expected_doc = hashlib.sha256(doc.read_text(encoding="utf-8").encode()).hexdigest()
    assert mapper._doc_cache[str(doc)]["content_hash"] == expected_doc
    assert len(mapper._code_cache[str(code)]["content_hash"]) == 64


def test_alert_fingerprint_is_stable_and_label_sensitive():
    manager = AlertManager()
    first = manager._generate_fingerprint("cpu", {"host": "a"})

    assert first == manager._generate_fingerprint("cpu", {"host": "a"})
    assert first != manager._generate_fingerprint("cpu", {"host": "b"})
    assert len(first) == 16
