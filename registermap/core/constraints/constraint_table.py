#
# Copyright 2017 Russell Smiley
#
# This file is part of registermap.
#
# registermap is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# registermap is distributed in the hope that it will be useful
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with registermap.  If not, see <http://www.gnu.org/licenses/>.
#

"""Define table of constraints."""

import collections
import logging

from ...exceptions import ConstraintError, ParseError
from ...export.io import yaml
from ...export.io.yaml.parameters import parse as ryp
from .. import AddressObservedElement, SizeObservedElement
from .constraints import (
    AbstractConstraint,
    AlignmentMemoryUnits,
    FixedAddress,
    FixedSizeMemoryUnits,
)

log = logging.getLogger(__name__)


class ConstraintTable(
    yaml.Import, yaml.Export, AddressObservedElement, SizeObservedElement
):
    """
    Express constraints to be applied to elements.

    Valid for RegisterMap, Module, Register or Field.

    The constraint table notifies registered observers about changes to address
    or size. The notifications are triggered by user modification of a
    constraint in the table.
    """

    VALID_CONSTRAINTS = collections.OrderedDict(
        [
            ("fixedAddress", FixedAddress),
            ("alignmentMemoryUnits", AlignmentMemoryUnits),
            ("fixedSizeMemoryUnits", FixedSizeMemoryUnits),
        ]
    )

    def __init__(self, memory, valid_constraints=None):
        super().__init__()

        self.__memory = memory
        self.__constraints = collections.OrderedDict()
        self.__notifiers = {
            "alignmentMemoryUnits": (
                self.address_change_notifier.notify_observers
            ),
            "fixedAddress": self.address_change_notifier.notify_observers,
            "fixedSizeMemoryUnits": self.size_change_notifier.notify_observers,
        }

        if valid_constraints is None:
            self.currently_valid_constraints = self.VALID_CONSTRAINTS.keys()
        else:
            assert all(
                {x in self.VALID_CONSTRAINTS for x in valid_constraints}
            ), "Constraints must be in the master constraint list, {0}".format(
                valid_constraints
            )

            self.currently_valid_constraints = valid_constraints

    @property
    def is_empty(self):
        return len(self.__constraints) == 0

    def __delitem__(self, key):
        log.debug("Deleting constraint, " + repr(key))
        self.__validate_get_item(key)
        del self.__constraints[key]
        self.__notifiers[key](self)

    def __getitem__(self, item):
        self.__validate_get_item(item)
        return self.__constraints[item].value

    def __validate_get_item(self, item):
        self.__validate_constraint_name(item)
        try:
            self.__constraints[item]
        except KeyError as e:
            raise ConstraintError(
                "Constraint not applied, {0}".format(repr(item))
            ) from e

    def __len__(self):
        return len(self.__constraints)

    def __setitem__(self, key, value):
        log.debug("Setting constraint value, " + repr(key) + ", " + repr(value))
        self.__validate_constraint_name(key)
        self.__constraints[key] = self.VALID_CONSTRAINTS[key](
            self.__memory, value
        )
        self.__validate_address_constraint_consistency()
        self.__notifiers[key](key)

    def __validate_constraint_name(self, name):
        if name not in self.VALID_CONSTRAINTS.keys():
            raise ConstraintError("Not a valid constraint, {0}".format(name))

        if name not in self.currently_valid_constraints:
            raise ConstraintError(
                "Constraint has been excluded from this ConstraintTable, "
                "{0}".format(name)
            )

    def __validate_address_constraint_consistency(self):
        if FixedAddress.name in self.__constraints.keys():
            test_address = self.__constraints[FixedAddress.name].value
        else:
            test_address = 0

        collected_addresses = []
        for constraint in self.__constraints.values():
            if (
                constraint.type
                == AbstractConstraint.constraint_types["address"]
            ):
                collected_addresses.append(constraint.calculate(test_address))

        if not all(collected_addresses[0] == x for x in collected_addresses):
            raise ConstraintError("Address constraints conflict")

    def apply_address_constraints(self, address_value):
        new_address = address_value
        for constraint in self.__constraints.values():
            if (
                constraint.type
                == AbstractConstraint.constraint_types["address"]
            ):
                new_address = constraint.calculate(address_value)
                address_value = new_address

        return new_address

    def apply_size_constraints(self, size_value):
        new_size = size_value
        for constraint in self.__constraints.values():
            if constraint.type == AbstractConstraint.constraint_types["size"]:
                new_size = constraint.calculate(size_value)
                size_value = new_size

        return new_size

    @classmethod
    def from_yamlData(cls, yaml_data, memory_space, optional=False):
        this_constraints = cls(memory_space)
        good_result = this_constraints.__decode_constraint_table(
            yaml_data, memory_space, optional=optional
        )

        if (not good_result) and (not optional):
            raise ParseError(
                "Processing constraint data failed. Check log for details. "
                + repr(yaml_data)
            )

        return this_constraints

    def __decode_constraint_table(
        self, yaml_data, memory_space, optional=False
    ):
        def record_constraint(name, value):
            nonlocal self

            self[name] = value

        def get_parameters(this_data):
            nonlocal self, memory_space

            # All constraints are optional
            # Expecting a list of constraints
            for constraint_class in self.VALID_CONSTRAINTS.values():
                constraint = constraint_class.from_yamlData(
                    this_data, memory_space, optional=True
                )
                if constraint is not None:
                    self.__constraints[constraint.name] = constraint

            return True

        key_name = "constraints"

        return ryp.complexParameter(
            yaml_data, key_name, get_parameters, optional=optional
        )

    def to_yamlData(self):
        parameters = list()

        for constraint in self.__constraints.values():
            parameters.append(constraint.to_yamlData())

        key_name = "constraints"
        yaml_data = {key_name: {}}

        for this_parameter in parameters:
            yaml_data[key_name].update(this_parameter)

        return yaml_data
