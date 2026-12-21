# nolog

Deterministic, rule-based on-call log triage tool.

## Architecture

```
redact -> parse -> give IDs (L001...) -> group repeats -> match rules
-> pick root -> build chain -> confidence -> severity -> warnings -> runbook -> report
```

## Setup (Windows PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Run

```powershell
python -m pytest -q
python -m nolog.cli analyze samples/sample_pool.log
python -m nolog.cli serve
```

## Evaluation

```powershell
python -m tools.generate --out samples/generated --seed 42
python -m tools.evaluate --manifest samples/generated/manifest.json
```

## Limits

- The evaluation dataset is synthetic and written by the same builder as the rules, so reported scores overstate real-world accuracy.
- Confidence is a heuristic score from rule weight and margin, not a calibrated probability.
- Fixes are displayed for operator review only; `nolog` never executes commands.
