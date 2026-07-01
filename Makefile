.PHONY: install run test demo

install:
	python3 -m venv .venv
	.venv/bin/pip install -r requirements.txt

run:
	.venv/bin/python app.py

test:
	.venv/bin/pytest

demo:
	.venv/bin/python demo/generate_evidence.py
