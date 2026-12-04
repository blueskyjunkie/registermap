#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

UV_RUN := uv run --no-sync
YAML_DIR := ../yaml

REGISTERMAP_YAML_FILE := $(YAML_DIR)/test-export.yml
REGISTERMAP_NAME := myRegisterMap

ON_TARGET_TRIPLE := thumbv7em-none-eabihf


.PHONY: all
all: clean export
	@status=0; \
	$(MAKE) on-target || status=1; \
	$(MAKE) off-target-tests || status=1; \
	exit $$status


.PHONY: export
export:
	$(UV_RUN) python3 $(YAML_DIR)/define_simple_register_map.py \
	  $(YAML_DIR)
	$(UV_RUN) export-map \
	  $(REGISTERMAP_YAML_FILE) \
	  --registermap-name $(REGISTERMAP_NAME) \
	  rust \
	  src


.PHONY: on-target
on-target:
	cargo build --target $(ON_TARGET_TRIPLE)


.PHONY: off-target-tests
off-target-tests:
	cargo test --features off-target


.PHONY: clean
clean:
	@rm -rf ./src/*.rs
	@rm -rf ./target
