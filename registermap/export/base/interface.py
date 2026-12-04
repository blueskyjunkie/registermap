#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

"""Define abstract interface for a register map language exporter."""

import abc
import typing


class LanguageParser(metaclass=abc.ABCMeta):
    """
    Interface of output language command line argument parsing for the `export-
    map` tool.
    """

    @abc.abstractmethod
    def acquire_options(
        self, parser_processed_arguments: typing.Any
    ) -> typing.Any:
        pass


class OutputInterface(metaclass=abc.ABCMeta):
    """Interface for register map export to a language."""

    @abc.abstractmethod
    def generate(
        self, registermap: typing.Any, registermap_name: str
    ) -> typing.Any:
        """
        Export a child specific representation of the given register map.

        :param registermap: RegisterMap object to be exported.
        :param registermap_name: Language specific name of register map.
        """
        pass


class TemplateInterface(metaclass=abc.ABCMeta):
    """Interface for template management."""

    @abc.abstractmethod
    def apply(self) -> typing.Any:
        pass
