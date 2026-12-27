# Structured Output — Internship Task 02

A Python project that makes AI-generated JSON reliable through a strict schema, local validation, and a bounded retry/repair path.

## Features

- Pydantic models define the required typed output (`TaskResult`, `TaskStep`, and `TaskStatus`).
- Strict validation rejects missing fields, wrong types, invalid enum values, extra fields, and out-of-range values.
- Retry and repair sends validation feedback and the previous response to the model, up to a configurable maximum number of attempts.
- Invalid data is never returned: the function returns a typed model only after validation succeeds, otherwise it raises an error.
- Pytest tests cover valid output, repair after invalid output, retry exhaustion, and empty input without requiring an API key.

## Example JSON

```json
{
  "task_name": "Prepare report",
  "status": "in_progress",
  "summary": "Collect the required information.",
  "steps": [
    {"title": "Gather data", "detail": "Collect source data.", "completed": false}
  ]
}
```

## Requirements

- Python 3.10+
- OpenAI API key for live model requests

## Setup

```bash
python -m venv .venv
```

Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
Copy-Item .env.example .env
```

macOS/Linux:

```bash
source .venv/bin/activate
cp .env.example .env
```

Install dependencies and add your API key to `.env`:

```bash
pip install -r requirements.txt
```

Set `OPENAI_API_KEY` in `.env`. Never commit this file.

## Run

```bash
python main.py "Prepare a report by collecting data, drafting findings, and reviewing the final document."
```

Optional model and retry settings:

```bash
python main.py "Plan a product launch" --model gpt-4o-mini --max-attempts 3
```

The command prints JSON only after it passes local schema validation.

## Tests (no API key needed)

```bash
pytest -q
```

## Project structure

```text
structured-output-task/
├── main.py
├── requirements.txt
├── .env.example
├── .gitignore
├── README.md
└── tests/
    └── test_structured_output.py
```

## Design decisions

1. Pydantic is the single source of truth for both the API JSON Schema and local validation.
2. Strict models forbid additional keys and enforce field constraints.
3. Retries are bounded to avoid infinite loops and uncontrolled API usage.
4. The model generator is injected into the validation function so retry behavior can be tested offline.
5. Secrets are loaded from environment variables and `.env` is excluded by `.gitignore`.

## Limitations

The live API call requires a valid API key and network access. API errors and incomplete/refusal responses are treated as failures; invalid or incomplete data is never passed to downstream code. Application-specific business rules should be added to the Pydantic models as needed.
