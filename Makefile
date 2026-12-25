# Developer checks. `make check` needs only Python and git; `make lint` also needs ruff and mypy
# (developer tools only, the toolkit itself has no dependencies).
PYTHON ?= python3
CLI = $(PYTHON) scripts/design_sensei.py

.PHONY: check test lint

check:
	$(PYTHON) -m unittest discover -s tests -t .
	$(CLI) catalog validate --strict
	$(CLI) index build --check
	$(CLI) licenses report --check
	$(CLI) tokens --budget-check

test:
	$(PYTHON) -m unittest discover -s tests -t .

lint:
	ruff check .
	mypy
