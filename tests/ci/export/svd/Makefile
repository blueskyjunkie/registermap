#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

UV_RUN := uv run --no-sync
YAML_DIR := ../yaml

REGISTERMAP_YAML_FILE := $(YAML_DIR)/test-export.yml
REGISTERMAP_NAME := myRegisterMap

OUTPUT_DIR := output
GENERATED_SVD := $(OUTPUT_DIR)/$(REGISTERMAP_NAME).svd
EXPECTED_SVD := ./expected-$(REGISTERMAP_NAME).svd


.PHONY: all
all: clean export check


.PHONY: export
export:
	$(UV_RUN) python3 $(YAML_DIR)/define_simple_register_map.py \
	  $(YAML_DIR)
	mkdir -p $(OUTPUT_DIR)
	$(UV_RUN) export-map \
	  $(REGISTERMAP_YAML_FILE) \
	  --registermap-name $(REGISTERMAP_NAME) \
	  svd \
	  $(OUTPUT_DIR)


.PHONY: check
check:
	$(UV_RUN) python3 ./check_svd.py $(GENERATED_SVD) $(EXPECTED_SVD)


.PHONY: clean
clean:
	@rm -rf $(OUTPUT_DIR)
