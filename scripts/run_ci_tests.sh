#!/usr/bin/env bash
#
# Copyright (c) 2026 Russell Smiley
# SPDX-License-Identifier: MIT
#

./run_formatting.sh
.venv/bin/mypy registermap
.venv/bin/pytest tests/ci

.venv/bin/pytest --cov=registermap --cov-report=term-missing tests/ci/unit
