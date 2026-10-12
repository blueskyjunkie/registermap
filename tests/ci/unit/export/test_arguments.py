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

import argparse

import pytest

from registermap.export.arguments import (
    MainParser,
    languages,
    parse_arguments,
)
from registermap.export.rust.options import RustOptions
from registermap.export.svd.options import SvdOptions


class TestExporterArgumentParser:
    def test_register_map_file_path(self):
        input_value = [
            "path/registerMapFile",
            "c++",
            "output/path",
        ]

        options_under_test = parse_arguments(input_value)

        assert input_value[0] == options_under_test.registermap_file

    def test_default_register_map_name(self):
        input_value = [
            "path/registerMapFile",
            "c++",
            "output/path",
        ]

        options_under_test = parse_arguments(input_value)

        assert "registermap" == options_under_test.registermap_name

    def test_missing_language_raises(self):
        input_value = [
            "path/registerMapFile",
        ]

        with pytest.raises(RuntimeError, match="^Language must be specified"):
            parse_arguments(input_value)

    def test_long_license_file_option(self):
        input_value = [
            "path/registerMapFile",
            "--license-file",
            "license/path",
            "c++",
            "output/path",
        ]

        options_under_test = parse_arguments(input_value)

        assert input_value[2] == options_under_test.license_file

    def test_short_license_file_option(self):
        input_value = [
            "path/registerMapFile",
            "-l",
            "license/path",
            "c++",
            "output/path",
        ]

        options_under_test = parse_arguments(input_value)

        assert input_value[2] == options_under_test.license_file

    def test_long_register_map_name_option(self):
        input_value = [
            "path/registerMapFile",
            "--registermap-name",
            "someName",
            "c++",
            "output/path",
        ]

        options_under_test = parse_arguments(input_value)

        assert input_value[2] == options_under_test.registermap_name

    def test_short_register_map_name_option(self):
        input_value = [
            "path/registerMapFile",
            "-n",
            "someName",
            "c++",
            "output/path",
        ]

        options_under_test = parse_arguments(input_value)

        assert input_value[2] == options_under_test.registermap_name

    def test_rust_language_parses(self):
        input_value = [
            "some/file",
            "rust",
            "some/output/path",
        ]

        options_under_test = parse_arguments(input_value)

        assert "rust" == options_under_test.language
        assert isinstance(options_under_test.language_options, RustOptions)
        assert "some/output/path" == options_under_test.language_options.output

    def test_svd_language_parses(self):
        input_value = [
            "some/file",
            "svd",
            "some/output/path",
        ]

        options_under_test = parse_arguments(input_value)

        assert "svd" == options_under_test.language
        assert isinstance(options_under_test.language_options, SvdOptions)
        assert "some/output/path" == options_under_test.language_options.output

    def test_svd_listed_in_languages(self):
        assert "svd" in languages

    def test_svd_listed_in_help_usage(self):
        usage = MainParser().parser.usage
        supported_block = usage.split("Supported languages include:")[1]

        assert "svd" in supported_block.split()


def _flatten(text: str) -> str:
    return " ".join(text.split())


def _positional_help(parser: argparse.ArgumentParser, dest: str) -> str:
    # argparse has no public API to read positional help, so this uses the
    # private ``_actions`` internals.
    for action in parser._actions:
        if action.dest == dest:
            return _flatten(action.help or "")
    raise AssertionError(f"no argument with dest {dest!r}")


class TestArgumentHelpText:
    @pytest.mark.parametrize("language", ["c", "c++", "rust", "svd"])
    def test_output_help_says_directory_must_exist(self, language):
        main_parser = MainParser().parser
        subparsers_action = next(
            x
            for x in main_parser._actions
            if isinstance(x, argparse._SubParsersAction)
        )
        help_text = _positional_help(
            subparsers_action.choices[language], "output"
        )

        assert "Created if not present" not in help_text
        assert "Existing directory" in help_text

    def test_registermap_file_help_describes_yaml_file(self):
        help_text = _positional_help(MainParser().parser, "registermap_file")

        assert "Append to an existing distribution package" not in help_text
        assert "YAML" in help_text
