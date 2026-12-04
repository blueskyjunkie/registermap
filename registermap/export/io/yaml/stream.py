#
# Copyright 2017 Russell Smiley
# SPDX-License-Identifier: MIT
#

import yaml


def load(filename):
    data = None
    with open(filename, "r") as yamlFile:
        data = yaml.safe_load(yamlFile)

    assert data is not None

    return data


def save(filename, data):
    with open(filename, "w") as yamlFile:
        yaml.dump(data, yamlFile)
