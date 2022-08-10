SOURCES=losscalculator tests utils/preprocessor.py setup.py
LENGTH=96

check: $(SOURCES)
	flake8 --max-line-length=$(LENGTH) $^
	black --check --line-length $(LENGTH) $^
	pylint -E --extension-pkg-whitelist='pydantic' $^

format: $(SOURCES)
	black --line-length $(LENGTH) $^
