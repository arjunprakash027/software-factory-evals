.PHONY: check

HARBOR_PYTHON ?= $(HOME)/.local/share/uv/tools/harbor/bin/python

check:
	python3 -m py_compile agents/__init__.py agents/agy_traced.py agents/agy_herdr_traced.py scripts/run_ab.py scripts/hc_shim.py scripts/herdr_metrics.py tasks/csv-report-fix/tests/test_outputs.py tasks/csv-report-fix/environment/app/src/csvreport/cli.py tasks/csv-report-fix/environment/app/tests/test_smoke.py tasks/anthropic-perf-takehome/tests/verify.py tasks/herdr-parallel-services/tests/test_outputs.py tests/test_summarizer.py tests/test_hc_shim.py tests/test_herdr_metrics.py
	python3 -m py_compile tasks/anthropic-perf-takehome/tests/build_kernel.py tasks/anthropic-perf-takehome/tests/score_instructions.py tasks/herdr-poc-eval/tests/test_outputs.py tasks/herdr-poc-eval/environment/app/data/generate_corpus.py tasks/herdr-find-best/tests/test_outputs.py tasks/herdr-fresh-lap/tests/test_outputs.py
	PYTHONPATH=tasks/csv-report-fix/environment/app/src python3 -m unittest discover -s tasks/csv-report-fix/environment/app/tests
	python3 -m unittest discover -s tests
	@if [ -x "$(HARBOR_PYTHON)" ]; then "$(HARBOR_PYTHON)" -m unittest discover -s tests; fi
