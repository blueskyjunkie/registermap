#!/usr/bin/env bash

#
# Copyright (c) 2026 Russell Smiley
# SPDX-License-Identifier: MIT
#

exporters=("c" "cpp" "yaml" "rust")

for exporter in "${exporters[@]}"; do
  make -C "tests/ci/export/${exporter}" all
done
