# Copyright 2026 Russell Smiley
# SPDX-License-Identifier: MIT

"""The project is MIT licensed; no file may still claim the previous licence."""

import pathlib
import tomllib

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[3]
SPDX = "SPDX-License-Identifier: MIT"
# Split so that this file does not match itself.
OLD_LICENSE = ("GNU General " + "Public", "GNU Lesser " + "General")

PACKAGE_SOURCES = sorted((ROOT / "registermap").rglob("*.py"))
SUPPORT_SOURCES = sorted(
    path
    for pattern in (
        "tests/**/*.py",
        "tests/ci/export/**/Makefile",
        "tests/ci/export/**/*.mk",
        "tests/ci/export/*/main.cpp",
        "tests/ci/export/*/tests/**/*.cpp",
        "tests/ci/export/*/tests/**/*.c",
        "scripts/*.sh",
    )
    for path in ROOT.glob(pattern)
)


def _name(path):
    return str(path.relative_to(ROOT))


def test_license_file_is_mit():
    assert (ROOT / "LICENSE").read_text().startswith("The MIT License")


def test_project_classifier_is_mit():
    with open(ROOT / "pyproject.toml", "rb") as stream:
        project = tomllib.load(stream)["project"]

    assert project["classifiers"] == ["License :: OSI Approved :: MIT License"]


@pytest.mark.parametrize("path", PACKAGE_SOURCES, ids=_name)
def test_package_source_declares_mit(path):
    assert SPDX in path.read_text()


@pytest.mark.parametrize("path", PACKAGE_SOURCES + SUPPORT_SOURCES, ids=_name)
def test_source_does_not_claim_previous_license(path):
    text = path.read_text()

    assert not any(old in text for old in OLD_LICENSE)
