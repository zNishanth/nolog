python -m pytest -q
python -m tools.generate --out samples/generated --seed 42
python -m tools.evaluate --manifest samples/generated/manifest.json
