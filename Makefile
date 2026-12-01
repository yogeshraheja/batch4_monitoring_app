.PHONY: venv install test run

venv:
	python3 -m venv .venv

install: venv
	.venv/bin/pip install -r requirements.txt

test:
	.venv/bin/pytest

run:
	FLASK_DEBUG=0 .venv/bin/python -m app