#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#


IDIOMATIC_REGISTERMAP_FILES := \
  memory.cpp \
  $(REGISTERMAP_NAME).cpp

IDIOMATIC_PREFIXED_REGISTERMAP_FILES := $(addprefix source/$(REGISTERMAP_NAME)/,$(IDIOMATIC_REGISTERMAP_FILES))

IDIOMATIC_TEST_FILES := \
  field.cpp \
  memory.cpp \
  register.cpp

IDIOMATIC_TEST_SOURCE := \
  $(IDIOMATIC_PREFIXED_REGISTERMAP_FILES) \
  $(addprefix tests/idiomatic/,$(IDIOMATIC_TEST_FILES))
