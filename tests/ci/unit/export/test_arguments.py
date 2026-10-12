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
