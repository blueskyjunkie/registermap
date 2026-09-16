#
# Copyright 2018 Russell Smiley
#
# This file is part of registerMap.
#
# registerMap is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# registerMap is distributed in the hope that it will be useful
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with registerMap.  If not, see <http://www.gnu.org/licenses/>.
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
