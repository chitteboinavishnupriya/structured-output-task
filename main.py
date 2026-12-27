"""Generate schema-validated JSON with a bounded retry/repair path."""
from __future__ import annotations

import argparse
import json
import os
import sys
from enum import Enum
from typing import Callable

from pydantic import BaseModel, ConfigDict, Field, ValidationError


class TaskStatus(str, Enum):
    NOT_STARTED = "not_started"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"


class TaskStep(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    title: str = Field(min_length=1, max_length=100)
    detail: str = Field(min_length=1, max_length=500)
    completed: bool


class TaskResult(BaseModel):
    """The only data shape the rest of the application is allowed to consume."""
    model_config = ConfigDict(extra="forbid", strict=True)
    task_name: str = Field(min_length=1, max_length=120)
    status: TaskStatus
    summary: str = Field(min_length=1, max_length=500)
    steps: list[TaskStep] = Field(min_length=1, max_length=10)


SYSTEM_PROMPT = """You convert a user's task description into a concise task record.
Return only data matching the supplied JSON schema. Do not invent completion:
mark steps completed only when the input clearly says they are done. If uncertain,
use in_progress or not_started. Keep the summary factual."""


def _request_model(client, model: str, task: str, repair_context: str = "") -> str:
    """Ask the model for strict JSON Schema output and return its text."""
    prompt = f"Task description:\n{task}"
    if repair_context:
        prompt += (
            "\n\nThe previous response failed local validation. Repair it. "
            "Validation feedback and previous response:\n" + repair_context
        )
    response = client.responses.create(
        model=model,
        input=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
        text={
            "format": {
                "type": "json_schema",
                "name": "task_result",
                "strict": True,
                "schema": TaskResult.model_json_schema(),
            }
        },
    )
    if getattr(response, "status", None) == "incomplete":
        details = getattr(response, "incomplete_details", None)
        raise RuntimeError(f"Model response was incomplete: {details}")
    output = getattr(response, "output_text", None)
    if not output:
        raise RuntimeError("The model returned no output text (it may have refused the request).")
    return output


def get_typed_result(
    task: str,
    generate: Callable[[str], str],
    max_attempts: int = 3,
) -> TaskResult:
    """Validate model JSON; retry with repair feedback; never return invalid data.

    The generator receives repair context (empty on first attempt) and returns raw JSON.
    It is injectable so the validation/retry behavior can be tested without an API key.
    """
    if not task.strip():
        raise ValueError("Task description cannot be empty.")
    if max_attempts < 1:
        raise ValueError("max_attempts must be at least 1.")

    repair_context = ""
    last_error: Exception | None = None
    for attempt in range(1, max_attempts + 1):
        raw = generate(repair_context)
        try:
            return TaskResult.model_validate_json(raw)
        except (ValidationError, ValueError, json.JSONDecodeError) as exc:
            last_error = exc
            repair_context = (
                f"Attempt {attempt} of {max_attempts}.\n"
                f"Validation error: {exc}\n"
                f"Previous raw response:\n{raw}"
            )
    raise RuntimeError(
        f"Could not obtain valid task JSON after {max_attempts} attempts. "
        f"Last validation error: {last_error}"
    ) from last_error


def main() -> int:
    from dotenv import load_dotenv
    from openai import OpenAI

    load_dotenv()
    parser = argparse.ArgumentParser(description="Turn a task description into reliable typed JSON.")
    parser.add_argument("task", nargs="?", help="Task description. If omitted, you'll be prompted.")
    parser.add_argument("--model", default=os.getenv("OPENAI_MODEL", "gpt-4o-mini"))
    parser.add_argument("--max-attempts", type=int, default=3)
    args = parser.parse_args()

    task = args.task or input("Describe the task: ").strip()
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        print("Error: set OPENAI_API_KEY in your environment or .env file.", file=sys.stderr)
        return 2

    client = OpenAI(api_key=api_key)
    try:
        result = get_typed_result(
            task,
            generate=lambda repair: _request_model(client, args.model, task, repair),
            max_attempts=args.max_attempts,
        )
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    # Only validated Pydantic data reaches this point.
    print(result.model_dump_json(indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
