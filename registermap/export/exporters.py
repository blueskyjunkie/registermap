#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

from .c import CArgumentParser
from .cpp import CppArgumentParser
from .rust import RustArgumentParser
from .svd import SvdArgumentParser

exporters = {
    "c++": CppArgumentParser,
    "c": CArgumentParser,
    "rust": RustArgumentParser,
    "svd": SvdArgumentParser,
}
