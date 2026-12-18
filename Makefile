.PHONY: venv install run test clean

venv:
	python3 -m venv .venv

install: venv
	.venv/bin/pip install -r requirements-dev.txt

run:
	@test -n "$$FADA_ADMIN_PASSWORD" || (echo "Set FADA_ADMIN_PASSWORD first" && exit 1)
	.venv/bin/python app.py

test:
	.venv/bin/pytest -q

clean:
	rm -rf .pytest_cache
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
