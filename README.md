# screenplan-contracts (Python)

Shared Pydantic models, JSON schemas, and validation helpers for ScreenPlan (Script, ScriptAction, ScriptActionLog, queue entries). Schemas come from [`screenplan-contracts`](https://github.com/takhogan/screenplan-contracts).

## Install

```bash
pip install -e packages/screenplan-contracts-py
```

Requires Python ≥ 3.9. It depends on `screenplan-contracts-schemas` by version
(`>=0.2,<0.3`); for local development install both checkouts editable:
`pip install -e ../screenplan-contracts -e .`

## Usage

```python
from screenplan_contracts.models import Script
from screenplan_contracts.validation import validate_script

script = Script.model_validate(payload)
validate_script(payload)  # raises jsonschema.ValidationError on failure
```

Modules:
- `models.py` — Pydantic v2 models.
- `validation.py` — `jsonschema`-based validators against the upstream schemas.

## Tests

```bash
python -m pytest packages/screenplan-contracts-py/tests
```

## License

Apache License 2.0: see [LICENSE](LICENSE). Versions before 0.2.0 were marked
ISC.
