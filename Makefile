SOURCES=losscalculator tests utils/preprocessor.py setup.py
LENGTH=96

check: $(SOURCES)
	flake8 --max-line-length=$(LENGTH) --exit-zero $^
	black --check --line-length $(LENGTH) $^ || true
	pylint -E --extension-pkg-whitelist='pydantic' $^ || true

format: $(SOURCES)
	black --line-length $(LENGTH) $^
