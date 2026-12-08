"""Tests for the complexity analyzer."""

from src.forensics.complexity_analyzer import ComplexityAnalyzer

PYTHON_SOURCE = '''
def classify(a, b):
    if a and b:
        return 1
    for item in range(a):
        if item or b:
            return 2
    return 0
'''

JAVASCRIPT_SOURCE = '''
function pick(a, b) {
  if (a && b) {
    return a ? 1 : 2;
  }
  return b || 0;
}
'''


def test_python_function_complexity_is_computed(tmp_path):
    source = tmp_path / "sample.py"
    source.write_text(PYTHON_SOURCE)

    result = ComplexityAnalyzer().analyze_file(str(source))

    assert [entity.entity_name for entity in result.entities] == ["classify"]
    entity = result.entities[0]
    assert entity.cyclomatic_complexity >= 5
    assert entity.cognitive_complexity > entity.cyclomatic_complexity - 1


def test_javascript_function_counts_symbolic_operators(tmp_path):
    source = tmp_path / "sample.js"
    source.write_text(JAVASCRIPT_SOURCE)

    result = ComplexityAnalyzer().analyze_file(str(source))

    entity = result.entities[0]
    assert entity.entity_name == "pick"
    # if, &&, ?, || each add to the cognitive score.
    assert entity.cognitive_complexity >= 4
