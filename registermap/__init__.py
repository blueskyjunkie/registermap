#
# Copyright 2016 Russell Smiley
# SPDX-License-Identifier: MIT
#

"""A framework for creating and maintaining register maps.

For integrated circuit design and embedded software development.
"""

from ._version import __version__  # noqa: F401
from .core._registermap import RegisterMap, load, save  # noqa: F401
from .exceptions import ConfigurationError, ParseError  # noqa: F401
