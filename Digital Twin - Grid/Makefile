PYTHON ?= python3
VENV ?= .venv
VENV_PYTHON := $(VENV)/bin/python

$(VENV_PYTHON):
	@test -x $(VENV_PYTHON) || $(PYTHON) -m venv $(VENV)

setup: $(VENV_PYTHON)
	$(VENV_PYTHON) -m pip install --upgrade pip
	$(VENV_PYTHON) -m pip install -r requirements.txt

demo: $(VENV_PYTHON)
	$(VENV_PYTHON) -m streamlit run src/app.py

test: $(VENV_PYTHON)
	PYTHONPATH=. $(VENV_PYTHON) -m pytest -q
