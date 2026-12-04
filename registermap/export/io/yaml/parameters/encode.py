#
# Copyright 2017 Russell Smiley
# SPDX-License-Identifier: MIT
#

from typing import Any

import yaml


def parameter(parameter_name: str | None, value: Any) -> dict[str | None, Any]:
    """
    Encode a simple parameter for yaml data.

    :param parameter_name: Name of yaml parameter.
    :param value: Parameter value in a format suitable for output to yaml.
    :return: Yaml data structure.
    """
    return {parameter_name: value}


# From http://stackoverflow.com/questions/18666816/using-python-to-dump-hexidecimals-into-yaml
class HexInt(int):
    pass


def hex_int_representer(dumper: yaml.Dumper, data: HexInt) -> yaml.ScalarNode:
    return yaml.ScalarNode("tag:yaml.org,2002:int", hex(data))


yaml.add_representer(HexInt, hex_int_representer)
