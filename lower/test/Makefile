# Test Makefile for ConsFlow
# Run all tests: make
# Run specific test: make test_constraints
# Run with verbose: make verbose

PYTHON = /tools/python/python/3.11.3/bin/python3.11
PYTEST = $(PYTHON) -m pytest
PYTEST_FLAGS = -v
ROOT_DIR = ..

.PHONY: all verbose clean test_constraints test_evaluator test_mapping test_reverse_map test_translate test_type test_bug8

all:
	cd $(ROOT_DIR) && $(PYTEST) test/ $(PYTEST_FLAGS) --ignore=test/failure --ignore=test/old

verbose:
	cd $(ROOT_DIR) && $(PYTEST) test/ $(PYTEST_FLAGS) --ignore=test/failure --ignore=test/old -s

# Individual test targets
test_constraints:
	cd $(ROOT_DIR) && $(PYTEST) test/test_for_constraints.py $(PYTEST_FLAGS)

test_evaluator:
	cd $(ROOT_DIR) && $(PYTEST) test/test_evaluator_unit_paren.py test/test_evaluator_unit_bitwise_paren.py $(PYTEST_FLAGS)

test_mapping:
	cd $(ROOT_DIR) && $(PYTEST) test/test_mapping.py $(PYTEST_FLAGS)

test_reverse_map:
	cd $(ROOT_DIR) && $(PYTEST) test/test_reverse_map.py $(PYTEST_FLAGS)

test_translate:
	cd $(ROOT_DIR) && $(PYTEST) test/test_translate_example.py $(PYTEST_FLAGS)

test_type:
	cd $(ROOT_DIR) && $(PYTEST) test/test_type.py test/test_type_2.py test/test_type_field.py $(PYTEST_FLAGS)

test_bug8:
	cd $(ROOT_DIR) && $(PYTEST) test/test_bug8_passthrough.py $(PYTEST_FLAGS)

clean:
	rm -rf __pycache__ .pytest_cache
	find . -name '*.pyc' -delete
	rm -f $(ROOT_DIR)/evaluate.log $(ROOT_DIR)/translate.log
