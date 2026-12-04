#
# Copyright 2017 Russell Smiley
# SPDX-License-Identifier: MIT
#

import abc


class Import(metaclass=abc.ABCMeta):
    @classmethod
    @abc.abstractmethod
    def from_yaml_data(cls, yamlData):
        """
        Use yamlData to initialize the object.

        :param yamlData: YAML data loaded using yaml.load
        :return: Created instance of class.
        """
        return


class Export(metaclass=abc.ABCMeta):
    @abc.abstractmethod
    def to_yaml_data(self):
        """
        Create the YAML data structure to be used by yaml.dump for YAML export.

        :return: YAML data structure
        """
        return
