# nolog

A deterministic, rule-based on-call log triage tool that reads mixed-format server logs and reports the root-cause service, fault type, evidence lines, causal chain, severity, and suggested fix. Runs 100% locally on CPU with zero external APIs or ML dependencies.

## Features

- Parses mixed log formats (`ISO-8601`, `JSON`, and `syslog`) without crashing on malformed lines
- Automatically redacts emails, IP addresses, tokens, and passwords before storage or display
- Pinpoints root-cause service using dependency-graph blame resolution (`blame: target` vs `self`)
- Caps repeat error noise so loud downstream errors don't mask the earlier root cause
- Detects early warnings (rising pool/disk usage, latency drift, retries, restarts, cert expiry)
- Local web UI with highlighted evidence lines, causal chain, incident history, feedback, and Markdown export

## Tech Stack

- Python 3.11+, FastAPI, Uvicorn, PyYAML
- SQLite (WAL mode) for incident history, feedback, and baseline templates
- Vanilla HTML, CSS, and JavaScript (no Node, Docker, or GPU required)
- Pytest + HTTPX for unit and API integration tests

## API

| Method | Endpoint | Description | Success |
|---|---|---|---|
| POST | `/triage` | Body: `{"logs": "..."}` | `200 OK` with root, fault, chain, evidence, fix |
| GET | `/incidents` | List recent triaged incidents | `200 OK` |
| GET | `/incidents/{id}` | Get full incident details + feedback | `200 OK` |
| POST | `/incidents/{id}/feedback` | Save corrected root/fault for an incident | `200 OK` |
| GET | `/incidents/{id}/report` | Export incident as Markdown | `200 OK` |
| GET | `/health` | Health check | `200 OK` |

## How it works

```
redact -> parse -> give IDs (L001...) -> group repeats -> match rules
-> pick root -> build chain -> confidence -> severity -> warnings -> runbook -> report
```

1. **Redact & Parse:** Sensitive fields are masked first, then each line is parsed into a structured entry with an ID (`L001`, `L002`, ...).
2. **Rule Matching & Blame:** 14 YAML fault rules match patterns and resolve `blame: target` using `config/services.yaml` (e.g., `api` logging `connection refused` to `db` blames `db`).
3. **Scoring & Chain:** Candidates are scored by pattern weight, earliness, downstream impact, and capped repeat count, then traced through the dependency graph.

## Setup (Windows)

```bat
git clone https://github.com/zNishanth/nolog.git
cd nolog
python -m venv .venv
.\.venv\Scripts\activate.bat
pip install -r requirements.txt
```

- **Analyze a file (CLI):** `python -m nolog.cli analyze samples\sample_pool.log`
- **Start Web UI & API:** `python -m nolog.cli serve` (open `http://127.0.0.1:8000`)

## Tests & Evaluation

```bat
python -m pytest -q
python -m tools.generate --out samples\generated --seed 42
python -m tools.evaluate --manifest samples\generated\manifest.json
```

## Features

- [x] Log redaction, mixed-format parser, and repeat grouping
- [x] 14 YAML fault rules with dependency-graph blame resolution
- [x] FastAPI backend, SQLite (WAL) storage, CLI, and local Web UI
- [x] Early warnings, evidence check, feedback store, and Markdown export
- [x] Synthetic log generator, evaluation script, and pytest suite
- [ ] Train a lightweight from-scratch log anomaly model to complement rule-based scoring

## Known limitations

- **Synthetic evaluation:** The generated dataset is written by the same builder as the rules, so evaluation scores overstate real-world accuracy.
- **Heuristic confidence:** Confidence is computed from rule score and margin, not a calibrated probability.
- **Read-only fixes:** Suggested fixes are displayed for operator review only; `nolog` never executes commands.
