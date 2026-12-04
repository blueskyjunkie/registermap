#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

UV_RUN := uv run --no-sync
YAML_DIR := ../yaml

REGISTERMAP_YAML_FILE := $(YAML_DIR)/test-export.yml
REGISTERMAP_NAME := myRegisterMap

include tests/idiomatic/idiomatic.mk


all: clean idiomatic-tests


.PHONY: idiomatic-tests
idiomatic-tests: OUTPUT_FILE=c-idiomatic-tests
idiomatic-tests: TEST_SOURCE=$(IDIOMATIC_TEST_SOURCE) main.cpp
idiomatic-tests: clean export build-tests run-tests


.PHONY: export
export:
	$(UV_RUN) python3 $(YAML_DIR)/define_simple_register_map.py \
	  $(YAML_DIR)
	$(UV_RUN) export-map \
	  $(REGISTERMAP_YAML_FILE) \
	  --registermap-name $(REGISTERMAP_NAME) \
	  c \
	  . \
	  --pack 1 \
	  --include-prefix some/path


.PHONY: build-tests
build-tests:
	g++ \
	-std=c++17 \
	-D OFF_TARGET_MEMORY \
	-D CATCH_CONFIG_NO_POSIX_SIGNALS \
	-I ./include \
	-o $(OUTPUT_FILE) \
	$(TEST_SOURCE)


.PHONY: run-tests
run-tests:
	./$(OUTPUT_FILE)


.PHONY: clean
clean:
	@rm -rf ./include/$(REGISTERMAP_NAME)
	@rm -rf ./source/*
	@rm -f ./c-idiomatic-tests
