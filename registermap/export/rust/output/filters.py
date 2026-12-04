#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#


def pascal_case(name: str) -> str:
    """
    Convert a snake_case (or single-word lowercase) identifier into
    UpperCamelCase, per FR-5's Rust type-naming convention.
    """
    return "".join(part.capitalize() for part in name.split("_"))
