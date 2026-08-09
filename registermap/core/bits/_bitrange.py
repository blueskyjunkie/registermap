#  Copyright (c) 2026 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.


"""Define register map bit range element."""

import logging
import typing

import pydantic

from ...exceptions import IntervalError
from ...export.io import yaml
from .._core import SizeObservedElement
from ..io_model.bitrange import BitRangeData, OptionalBitRangeData

log = logging.getLogger(__name__)

T = typing.TypeVar("T", bound="BitRange")

ContainerValue = typing.Union[set, tuple, list]
OptionalValue = typing.Optional[ContainerValue]


class BitRange(SizeObservedElement, yaml.Export, yaml.Import):
    """Representation of a closed interval of bit indices.

    The interval can be imported to, and exported from, a YAML file.

    Wraps a `BitRangeData`, which owns the actual "[start:end]" YAML
    representation and its parsing/serialization; this class layers the
    set-like value semantics (equality, hashing, membership in a
    `BitMap`) that consumers of the public `RegisterMap` API rely on.
    """

    __key_name = "range"
    __valid_containers = (set, tuple, list)

    __base: typing.Optional[BitRangeData]

    def __init__(self: T, value: OptionalValue = None) -> None:
        super().__init__()

        self.__base = self.__build_base(value) if value is not None else None

    @classmethod
    def __build_base(
        cls: typing.Type["BitRange"], value: ContainerValue
    ) -> BitRangeData:
        cls.__validate_value(value)

        return BitRangeData.from_indices(min(value), max(value))

    @classmethod
    def __validate_value(
        cls: typing.Type["BitRange"], value: typing.Any
    ) -> None:
        error_message = (
            f"Interval must be a set of one or two positive integers, {value}"
        )

        if not isinstance(value, cls.__valid_containers):
            raise IntervalError(error_message)

        if any(not isinstance(x, int) for x in value):
            raise IntervalError(error_message)

        if any(x < 0 for x in value):
            raise IntervalError(error_message)

        if len(value) not in [1, 2]:
            raise IntervalError(error_message)

    @property
    def value(self: T) -> typing.Optional[frozenset]:
        if self.__base is None:
            return None

        return frozenset((self.__base.start, self.__base.end))

    @value.setter
    def value(self: T, value: ContainerValue) -> None:
        self.__base = self.__build_base(value)
        log.debug("Notifying of a bit range value change")
        self.size_change_notifier.notify_observers()

    @property
    def max_value(self: T) -> int:
        max_value = pow(2, self.number_bits) - 1

        return max_value

    @staticmethod
    def __calculate_number_bits(value: ContainerValue) -> int:
        return max(value) - min(value) + 1

    @property
    def number_bits(self: T) -> int:
        if self.__base is None:
            return_value = 0
        else:
            return_value = self.__base.end - self.__base.start + 1
        return return_value

    def __eq__(self: T, other: typing.Any) -> bool:
        if other is None:
            is_equal = self.value is None
        elif isinstance(other, self.__valid_containers):
            is_equal = self.value == frozenset(other)
        elif isinstance(other, BitRange):
            is_equal = self.value == other.value
        else:
            is_equal = NotImplemented

        return is_equal

    def __ne__(self: T, other: typing.Any) -> bool:
        is_equal = self.__eq__(other)

        if is_equal is NotImplemented:
            return is_equal

        return not is_equal

    def __hash__(self: T) -> int:
        return hash(self.value)

    @classmethod
    def from_yaml_data(cls: typing.Type[T], yaml_data: dict) -> T:
        # TODO: Eventually transition fully to pydantic parsing and the
        #       from_yaml_data and to_yaml_data methods will be obsolete.
        bit_range = cls()
        bit_range.__base = pydantic.TypeAdapter(
            OptionalBitRangeData
        ).validate_python(yaml_data[bit_range.__key_name])

        return bit_range

    def to_yaml_data(self: T) -> dict:
        # TODO: Eventually transition fully to pydantic parsing and the
        #       from_yaml_data and to_yaml_data methods will be obsolete.
        yaml_data = {
            self.__key_name: (
                str(self.__base) if self.__base is not None else None
            )
        }

        return yaml_data
