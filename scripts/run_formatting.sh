#!/usr/bin/env bash

#
# Copyright (c) 2026 Russell Smiley
# SPDX-License-Identifier: MIT
#

uv run ruff format .
uv run ruff check --fix registermap tests
