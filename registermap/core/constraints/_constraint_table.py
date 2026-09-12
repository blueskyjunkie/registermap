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
import typing

import pydantic

from ...exceptions import ConstraintError, ParseError
from ...export.io import yaml
from .. import AddressObservedElement, SizeObservedElement
from .._observable import Observable
from ..io_model import ConstraintCollection as ConstraintCollectionBase
from ._constraints import (
    AbstractConstraint,
    AlignmentMemoryUnits,
    FixedAddress,
    FixedSizeMemoryUnits,
)

log = logging.getLogger(__name__)

# `AbstractConstraint` doesn't formally declare `name`/`type` (they're
# duck-typed across the three concrete constraints), so a Union of the
# concretes is used wherever those members are accessed.
ConcreteConstraint = typing.Union[
    AlignmentMemoryUnits, FixedAddress, FixedSizeMemoryUnits
]

# Maps ConstraintTable's own constraint keys to ConstraintCollection's field
# names, in VALID_CONSTRAINTS order.
_COLLECTION_FIELD_NAMES: typing.Dict[str, str] = {
    "fixedAddress": "fixed_address",
    "alignmentMemoryUnits": "memory_alignment",
    "fixedSizeMemoryUnits": "fixed_size",
}

_T = typing.TypeVar("_T", bound="ConstraintTable")


class ConstraintTable(
    yaml.Import, yaml.Export, AddressObservedElement, SizeObservedElement
):
    """Express constraints to be applied to elements.

    Valid for RegisterMap, Module, Register or Field.

    The constraint table notifies registered observers about changes to address
    or size. The notifications are triggered by user modification of a
    constraint in the table.
    """

    VALID_CONSTRAINTS: typing.Dict[str, typing.Type[ConcreteConstraint]] = (
        collections.OrderedDict(
            [
                ("fixedAddress", FixedAddress),
                ("alignmentMemoryUnits", AlignmentMemoryUnits),
                ("fixedSizeMemoryUnits", FixedSizeMemoryUnits),
            ]
        )
    )

    __key_name = "constraints"

    def __init__(
        self: _T,
        memory: typing.Any,
        valid_constraints: typing.Optional[typing.Collection[str]] = None,
    ) -> None:
        super().__init__()

        self.__memory = memory
        self.__constraints: typing.Dict[str, ConcreteConstraint] = (
            collections.OrderedDict()
        )
        self.__notifiers: typing.Dict[str, typing.Callable[..., None]] = {
            "alignmentMemoryUnits": (
                self.address_change_notifier.notify_observers
            ),
            "fixedAddress": self.address_change_notifier.notify_observers,
            "fixedSizeMemoryUnits": self.size_change_notifier.notify_observers,
        }

        # specs/system/004-io-model-migration/ RN5: generic "the set of
        # constraints changed" notifier (set/delete/load), distinct from the
        # per-key address/size notifiers above.
        self.constraints_change_notifier = Observable()

        self.currently_valid_constraints: typing.Collection[str]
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
    def is_empty(self: _T) -> bool:
        return len(self.__constraints) == 0

    def __delitem__(self: _T, key: str) -> None:
        log.debug("Deleting constraint, " + repr(key))
        self.__validate_get_item(key)
        del self.__constraints[key]
        self.__notifiers[key](self)
        self.constraints_change_notifier.notify_observers()

    def __getitem__(self: _T, item: str) -> typing.Optional[int]:
        self.__validate_get_item(item)
        return self.__constraints[item].value

    def __validate_get_item(self: _T, item: str) -> None:
        self.__validate_constraint_name(item)
        try:
            self.__constraints[item]
        except KeyError as e:
            raise ConstraintError(
                "Constraint not applied, {0}".format(repr(item))
            ) from e

    def __len__(self: _T) -> int:
        return len(self.__constraints)

    def __setitem__(self: _T, key: str, value: typing.Optional[int]) -> None:
        log.debug("Setting constraint value, " + repr(key) + ", " + repr(value))
        self.__validate_constraint_name(key)
        self.__constraints[key] = self.VALID_CONSTRAINTS[key](
            self.__memory, value
        )
        self.__validate_address_constraint_consistency()
        self.__notifiers[key](key)
        self.constraints_change_notifier.notify_observers()

    def __validate_constraint_name(self: _T, name: str) -> None:
        if name not in self.VALID_CONSTRAINTS.keys():
            raise ConstraintError("Not a valid constraint, {0}".format(name))

        if name not in self.currently_valid_constraints:
            raise ConstraintError(
                "Constraint has been excluded from this ConstraintTable, "
                "{0}".format(name)
            )

    def __validate_address_constraint_consistency(self: _T) -> None:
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

    def apply_address_constraints(
        self: _T, address_value: typing.Optional[int]
    ) -> typing.Optional[int]:
        new_address = address_value
        for constraint in self.__constraints.values():
            if (
                constraint.type
                == AbstractConstraint.constraint_types["address"]
            ):
                new_address = constraint.calculate(address_value)
                address_value = new_address

        return new_address

    def apply_size_constraints(
        self: _T, size_value: typing.Optional[int]
    ) -> typing.Optional[int]:
        new_size = size_value
        for constraint in self.__constraints.values():
            if constraint.type == AbstractConstraint.constraint_types["size"]:
                new_size = constraint.calculate(size_value)
                size_value = new_size

        return new_size

    @classmethod
    def from_data(
        cls: typing.Type[_T],
        model: ConstraintCollectionBase,
        memory_space: typing.Any,
    ) -> _T:
        """Build a ConstraintTable directly from an already-validated
        io_model.ConstraintCollection (specs/system/004-io-model-migration/
        RM5.3), reusing __apply_collection instead of re-deriving parsing/
        validation logic that from_yaml_data needs (this path has no raw dict
        to parse and no ParseError to catch/re-raise -- the model is already
        valid).
        """
        this_constraints = cls(memory_space)
        this_constraints.__apply_collection(model, memory_space)
        return this_constraints

    @classmethod
    def from_yaml_data(  # type: ignore[override]
        cls: typing.Type[_T],
        yaml_data: dict,
        memory_space: typing.Any,
        optional: bool = False,
    ) -> _T:
        # `memory_space` is required here to construct the table, unlike the
        # base `yaml.Import.from_yaml_data(cls, yamlData)` contract.
        this_constraints = cls(memory_space)

        if this_constraints.__key_name in yaml_data:
            try:
                collection = ConstraintCollectionBase.model_validate(
                    yaml_data[this_constraints.__key_name]
                )
            except pydantic.ValidationError as e:
                raise ParseError(
                    "Processing constraint data failed. Check log for "
                    "details. " + repr(yaml_data)
                ) from e

            this_constraints.__apply_collection(collection, memory_space)
        elif not optional:
            raise ParseError(
                "Processing constraint data failed. Check log for details. "
                + repr(yaml_data)
            )

        return this_constraints

    def __apply_collection(
        self: _T,
        collection: ConstraintCollectionBase,
        memory_space: typing.Any,
    ) -> None:
        # Bypasses __setitem__ deliberately: loading shouldn't re-trigger
        # per-constraint address/size-change notifications.
        for key, field_name in _COLLECTION_FIELD_NAMES.items():
            value = getattr(collection, field_name)
            if value is not None:
                self.__constraints[key] = self.VALID_CONSTRAINTS[key](
                    memory_space, value
                )
        self.constraints_change_notifier.notify_observers()

    def to_yaml_data(self: _T) -> dict:
        field_values = {
            _COLLECTION_FIELD_NAMES[key]: constraint.value
            for key, constraint in self.__constraints.items()
        }
        collection = ConstraintCollectionBase(**field_values)

        return {
            self.__key_name: collection.model_dump(
                by_alias=True, exclude_none=True
            )
        }
