# Contributing to Fada & Livesta

Thanks for considering a contribution! This project is intentionally small and
easy to run locally.

## Development setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
export FADA_ADMIN_PASSWORD="dev-password"
export FADA_SECRET_KEY="dev-secret"
pytest -q
```

## Guidelines

1. Keep the JSON data format backward compatible unless the change is
   discussed first.
2. Never commit real customer data or credentials; use synthetic demo data.
3. Add or update tests for validation, store, API, and admin behavior changes.
4. Keep dependencies minimal and pin new ones in `requirements.txt`.
5. Follow the existing style: type hints on Python functions, small pure
   validation helpers, and plain Jinja templates with no build step.
6. Run `pytest -q` before opening a pull request and describe the user-facing
   change in the PR.

## Reporting bugs

Include the Python version, steps to reproduce, expected vs actual behavior,
and any relevant traceback. For security issues see [`SECURITY.md`](SECURITY.md).
