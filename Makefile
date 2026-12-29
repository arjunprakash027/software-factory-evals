.PHONY: check

check:
	python3 -m py_compile scripts/run_ab.py tasks/csv-report-fix/tests/test_outputs.py tasks/csv-report-fix/environment/app/src/csvreport/cli.py tasks/csv-report-fix/environment/app/tests/test_smoke.py tests/test_summarizer.py
	PYTHONPATH=tasks/csv-report-fix/environment/app/src python3 -m unittest discover -s tasks/csv-report-fix/environment/app/tests
	python3 -m unittest discover -s tests
