#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

UV_RUN := uv run --no-sync
YAML_DIR := yaml

all: clean
	$(UV_RUN) python3 \
	  "./define_simple_register_map.py" \
	  "."
	@diff -q "./test-export.yml" "./expected-export.yml" || \
	  (echo "FAILED: YAML files are not identical"; exit 1)
	@rm -f ./test-export.yml

.PHONY: clean
clean:
	@rm -f "./test-export.yml"
