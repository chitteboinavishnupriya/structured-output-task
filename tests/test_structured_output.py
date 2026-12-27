import pytest
from pydantic import ValidationError

from main import TaskResult, TaskStatus, get_typed_result

VALID = '''{
  "task_name": "Prepare report",
  "status": "in_progress",
  "summary": "Collect the required information.",
  "steps": [
    {"title": "Gather data", "detail": "Collect source data.", "completed": false}
  ]
}'''


def test_valid_json_returns_typed_model():
    result = get_typed_result("Prepare report", lambda _: VALID)
    assert isinstance(result, TaskResult)
    assert result.status is TaskStatus.IN_PROGRESS
    assert result.steps[0].completed is False


def test_invalid_output_is_rejected_then_repaired():
    calls = []
    outputs = ['{"task_name": "Missing required fields"}', VALID]

    def fake_generate(repair_context):
        calls.append(repair_context)
        return outputs.pop(0)

    result = get_typed_result("Prepare report", fake_generate, max_attempts=2)
    assert result.task_name == "Prepare report"
    assert len(calls) == 2
    assert "Validation error" in calls[1]


def test_invalid_output_never_leaks_after_retries():
    with pytest.raises(RuntimeError, match="after 2 attempts"):
        get_typed_result("Prepare report", lambda _: '{"wrong": true}', max_attempts=2)


def test_empty_task_is_rejected_before_model_call():
    called = False

    def should_not_run(_):
        nonlocal called
        called = True
        return VALID

    with pytest.raises(ValueError, match="cannot be empty"):
        get_typed_result("  ", should_not_run)
    assert called is False
