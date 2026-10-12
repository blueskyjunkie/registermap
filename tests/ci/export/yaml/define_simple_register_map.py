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

# Shared input: consumed by the c, cpp, rust and svd export harnesses as well as
# yaml. Changing the map requires updating each harness's expected output.

import argparse
import os
import sys

import yaml

from registermap import RegisterMap


def parseArguments(commandLineArguments):
    parser = argparse.ArgumentParser(description="Generate test-export.yml")
    parser.add_argument(
        "output", help="Path to directory location of test-export.yml"
    )

    arguments = parser.parse_args(commandLineArguments)

    return arguments.output


def main():
    outputDir = parseArguments(sys.argv[1:])
    rm = RegisterMap()

    m1 = rm.add_module("m1")

    # Define a 2 byte register
    r1 = m1.add_register("r1")
    r1.add_field("f1", (0, 10))

    m2 = rm.add_module("m2")

    # Define a multi field single byte register
    m2r2 = m2.add_register("r2")
    m2r2.add_field("f2", (0, 3))
    m2r2.add_field("f3", (4, 6))

    # Define a multi field register with non contiguous fields
    r3 = m2.add_register("r3")
    r3.add_field("f4", (2, 3))
    r3.add_field("f5", (5, 7))

    m3 = rm.add_module("m3")

    # Define a register with the same name as a register in another module
    m3r2 = m3.add_register("r2")
    # Define the field as the same size as m2.r2.f2 for convenience of
    # comparing in a test.
    m3r2.add_field("f6", (0, 3))

    # Define a register at a fixed address such that there is a gap between
    # it and the previous register.
    # Make sure the fixed address is not on a word boundary.
    r4 = m3.add_register("r4")
    r4["constraints"]["fixedAddress"] = 0x21

    r4.add_field("f7", (0, 31))

    yamlData = rm.to_yaml_data()
    with open(os.path.join(outputDir, "test-export.yml"), "w") as fileObject:
        yaml.dump(yamlData, fileObject)


if __name__ == "__main__":
    main()
