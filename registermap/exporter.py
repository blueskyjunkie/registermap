#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

import logging
import sys

import yaml

from .core._registermap import RegisterMap
from .exceptions import ConfigurationError
from .export import parse_arguments

log = logging.getLogger(__name__)


def acquire_license_text(license_text_file):
    if license_text_file is not None:
        with open(license_text_file, "r") as file_object:
            license_text_lines = file_object.readlines()
    else:
        license_text_lines = list()

    return license_text_lines


def acquire_registermap(registermap_file):
    with open(registermap_file, "r") as file_object:
        yaml_data = yaml.safe_load(file_object)

    if yaml_data is None:
        # Register map file was empty
        registermap = None
    else:
        registermap = RegisterMap.from_yaml_data(yaml_data)

    return registermap


def _require_byte_multiple_memory_unit(
    registermap: RegisterMap, language: str
) -> None:
    memory_unit_bits = registermap.memory.memory_unit_bits
    if memory_unit_bits < 1 or memory_unit_bits % 8 != 0:
        raise ConfigurationError(
            "{0} export requires memory_unit_bits to be a positive multiple "
            "of 8 (byte-addressed output); got memory_unit_bits={1}.".format(
                language, memory_unit_bits
            )
        )


def main(command_line_arguments):
    exporter_options = parse_arguments(command_line_arguments)

    license_text = acquire_license_text(exporter_options.license_file)
    registermap = acquire_registermap(exporter_options.registermap_file)

    if registermap is None:
        log.warning(
            "Empty register map exports no code, {0}".format(
                exporter_options.registermap_file
            )
        )
    else:
        _require_byte_multiple_memory_unit(
            registermap, exporter_options.language
        )
        this_generator = exporter_options.language_options.generator(
            exporter_options.language_options,
            license_text_lines=license_text,
        )

        this_generator.generate(registermap, exporter_options.registermap_name)


def entry():
    main(sys.argv[1:])


if __name__ == "__main__":
    main(sys.argv[1:])
