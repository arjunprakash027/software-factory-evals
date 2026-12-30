.PHONY: check

HARBOR_PYTHON ?= $(HOME)/.local/share/uv/tools/harbor/bin/python

check:
	python3 -m py_compile agents/__init__.py agents/agy_traced.py scripts/run_ab.py tasks/csv-report-fix/tests/test_outputs.py tasks/csv-report-fix/environment/app/src/csvreport/cli.py tasks/csv-report-fix/environment/app/tests/test_smoke.py tasks/anthropic-perf-takehome/tests/verify.py tests/test_summarizer.py
	python3 -m py_compile tasks/anthropic-perf-takehome/tests/build_kernel.py tasks/anthropic-perf-takehome/tests/score_instructions.py
	PYTHONPATH=tasks/csv-report-fix/environment/app/src python3 -m unittest discover -s tasks/csv-report-fix/environment/app/tests
	python3 -m unittest discover -s tests
	@if [ -x "$(HARBOR_PYTHON)" ]; then "$(HARBOR_PYTHON)" -m unittest discover -s tests; fi
