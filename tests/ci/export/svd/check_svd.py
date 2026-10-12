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

"""
Compare a generated SVD file with an expected SVD file.

Comments and insignificant whitespace are ignored. Exits non-zero if the files
differ or either is missing.
"""

import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def _text(element: ET.Element) -> str:
    return (element.text or "").strip()


def compare_elements(
    generated: ET.Element, expected: ET.Element, path: str
) -> list[str]:
    """Recursively compare two elements, returning path-based differences."""
    here = f"{path}/{expected.tag}"
    differences: list[str] = []

    if generated.tag != expected.tag:
        return [f"{path}: tag {generated.tag!r} != expected {expected.tag!r}"]

    if generated.attrib != expected.attrib:
        differences.append(
            f"{here}: attributes {generated.attrib!r} "
            f"!= expected {expected.attrib!r}"
        )

    if _text(generated) != _text(expected):
        differences.append(
            f"{here}: text {_text(generated)!r} != expected {_text(expected)!r}"
        )

    generated_children = list(generated)
    expected_children = list(expected)
    if len(generated_children) != len(expected_children):
        differences.append(
            f"{here}: {len(generated_children)} children "
            f"!= expected {len(expected_children)} "
            f"({[c.tag for c in generated_children]} "
            f"vs {[c.tag for c in expected_children]})"
        )

    for index, (gen_child, exp_child) in enumerate(
        zip(generated_children, expected_children, strict=False)
    ):
        differences.extend(
            compare_elements(gen_child, exp_child, f"{here}[{index}]")
        )

    return differences


def _parse(file_path: Path) -> ET.Element:
    return ET.parse(file_path).getroot()


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(
            "usage: check_svd.py <generated.svd> <expected.svd>",
            file=sys.stderr,
        )
        return 2

    generated_path = Path(argv[1])
    expected_path = Path(argv[2])

    for file_path in (generated_path, expected_path):
        if not file_path.is_file():
            print(f"FAILED: file not found: {file_path}", file=sys.stderr)
            return 1

    try:
        differences = compare_elements(
            _parse(generated_path), _parse(expected_path), ""
        )
    except ET.ParseError as error:
        print(f"FAILED: XML parse error: {error}", file=sys.stderr)
        return 1

    if differences:
        print("FAILED: SVD files differ:", file=sys.stderr)
        for difference in differences:
            print(f"  {difference}", file=sys.stderr)
        return 1

    print("SVD files match")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
