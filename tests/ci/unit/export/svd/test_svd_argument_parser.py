#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

import argparse

import pytest

from registermap.export.svd.arguments import SvdArgumentParser
from registermap.export.svd.options import SvdOptions
from registermap.export.svd.register_map import Output


class TestSvdArgumentParser:
    @pytest.fixture()
    def elements_context(self):
        self.argument_parser = argparse.ArgumentParser()

        self.language_parsers = self.argument_parser.add_subparsers(
            dest="language", title="language"
        )
        self.parser_under_test = SvdArgumentParser(self.language_parsers)

    def test_output_specified(self, elements_context):
        input_value = [
            "svd",
            "some/path",
        ]
        args = self.argument_parser.parse_args(input_value)

        actual_value = self.parser_under_test.acquire_options(args)

        assert isinstance(actual_value, SvdOptions)
        assert input_value[1] == actual_value.output
        assert Output == actual_value.generator

    def test_missing_output_raises(self, elements_context):
        input_value = [
            "svd",
        ]
        with pytest.raises(SystemExit):
            self.argument_parser.parse_args(input_value)
