#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

from registermap.export.exporters import exporters
from registermap.export.rust.arguments import RustArgumentParser
from registermap.export.svd.arguments import SvdArgumentParser


class TestExporters:
    def test_rust_is_registered(self):
        assert exporters["rust"] is RustArgumentParser

    def test_svd_is_registered(self):
        assert exporters["svd"] is SvdArgumentParser
