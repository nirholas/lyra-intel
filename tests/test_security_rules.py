"""Tests for the built-in security rules."""

import re

from src.security.scanner import SecurityScanner


def test_every_default_rule_pattern_compiles():
    """scan_file skips a rule whose pattern fails to compile, so a bad one disables it silently."""
    for rule in SecurityScanner()._rules:
        try:
            re.compile(rule["pattern"], re.MULTILINE)
        except re.error as error:
            raise AssertionError(f"{rule['id']} does not compile: {error}")


def test_eval_call_is_reported_on_its_line():
    findings = SecurityScanner().scan_file("job.py", "x = 1\nresult = eval(user_input)\n")

    eval_findings = [f for f in findings if f.title == "Eval Usage"]
    assert len(eval_findings) == 1
    assert eval_findings[0].line_number == 2


def test_eval_in_a_comment_is_ignored():
    findings = SecurityScanner().scan_file("job.py", "# never call eval(x) here\nvalue = 1\n")

    assert [f for f in findings if f.title == "Eval Usage"] == []
