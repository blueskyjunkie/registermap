#
# Copyright 2016 Russell Smiley
# SPDX-License-Identifier: MIT
#


class ConfigurationError(Exception):
    pass


class ConstraintError(Exception):
    pass


class IntervalError(Exception):
    """General interval error."""

    pass


class ParseError(Exception):
    pass
