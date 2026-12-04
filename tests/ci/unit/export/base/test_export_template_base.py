#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

import os

import pytest

from registermap.export.base.template import TemplateBase


class TestExportTemplateBase:
    @pytest.fixture()
    def elements_context(self):
        self.include_directory = "include/path"
        self.source_directory = "source/path"

    def test_defaults(self, elements_context):
        expected_template_dir = "templates"

        paths = TemplateBase.Paths()
        paths.include_directory = self.include_directory
        paths.source_directory = self.source_directory
        paths.template_package_path = "registermap.export.c.output"

        output_under_test = TemplateBase(paths)

        assert expected_template_dir == output_under_test.template_directory
        assert (
            self.include_directory == output_under_test.paths.include_directory
        )
        assert self.source_directory == output_under_test.paths.source_directory
        assert list() == output_under_test.created_directories
        assert list() == output_under_test.created_files

    def test_template_license_text_lines(self, elements_context):
        lines = [
            "this line",
            "another line",
        ]

        paths = TemplateBase.Paths()
        paths.include_directory = self.include_directory
        paths.source_directory = self.source_directory
        paths.template_package_path = "registermap.export.c.output"

        output_under_test = TemplateBase(paths, license_text_lines=lines)

        assert lines == output_under_test.license_text_lines

    def test_template_subdir(self, elements_context, mocker):
        subdir = "thisSubdir"

        expected_value = os.path.join("templates", subdir)

        paths = TemplateBase.Paths()
        paths.include_directory = self.include_directory
        paths.source_directory = self.source_directory
        paths.template_package_path = "registermap.export.c.output"

        pl = mocker.patch(
            "registermap.export.base.template.jinja2.PackageLoader"
        )

        output_under_test = TemplateBase(paths, subdir=subdir)

        actual_value = output_under_test.template_directory

        pl.assert_called_once_with(
            mocker.ANY, os.path.join("templates", subdir)
        )
        assert expected_value == actual_value

    def test_create_directory(self, elements_context, mocker):
        paths = TemplateBase.Paths()
        paths.include_directory = self.include_directory
        paths.source_directory = self.source_directory
        paths.template_package_path = "registermap.export.c.output"

        output_under_test = TemplateBase(paths)

        expected_value = "some/path"

        mock_makedirs = mocker.patch(
            "registermap.export.base.template.os.makedirs"
        )
        output_under_test.create_directory(expected_value)

        mock_makedirs.assert_called_once_with(expected_value, exist_ok=True)

        assert 1 == len(output_under_test.created_directories)
        assert expected_value in output_under_test.created_directories
