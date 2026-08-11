#  Copyright (c) 2026 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.

#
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

import collections
import typing

from ...exceptions import ConfigurationError
from ...export.io import yaml
from ...export.io.yaml.parameters import encode as rye
from ..interval import is_overlap
from ..io_model import StructuredName
from ._bitrange import BitRange, ContainerValue


class SourceIntervalError(ConfigurationError):
    pass


class DestinationIntervalError(ConfigurationError):
    pass


class MapElement(typing.Protocol):
    """Structural type for anything a `BitMap` can map bits to/from.

    Matches `BitStoreInterface` plus `canonical_id`, without importing it
    (or the concrete `Field`/`Register` classes) here, since that import
    would be circular: `BitStoreInterface.bit_map` is typed as `BitMap`,
    the class this module defines.
    """

    @property
    def bit_map(self) -> "BitMap": ...

    @property
    def canonical_id(self) -> str: ...

    @property
    def id(self) -> int: ...

    @property
    def size_bits(self) -> int: ...

    @property
    def structured_name(self) -> typing.Optional[StructuredName]: ...


class DestinationData(typing.TypedDict):
    interval: BitRange
    destination: MapElement


DestinationSet = typing.Set[MapElement]
IntervalMap = typing.Dict[BitRange, BitRange]
IntervalSet = typing.Set[BitRange]
SourceMap = typing.Dict[BitRange, DestinationData]

# `interval` arguments accept either an already-built BitRange, or a raw
# set/tuple/list of bit indices (as BitRange itself accepts on construction).
IntervalArg = typing.Union[BitRange, ContainerValue]

_T = typing.TypeVar("_T", bound="BitMap")


class BitMap(yaml.Export):
    """Map bits from a source to a destination.

    Assumes a single destination with multiple sources.
    eg. A register (source) maps its bits to multiple bit fields (destinations).
        A bit field (source) maps its bits to multiple registers (destinations).
    """

    __key_name = "bitmap"

    __source: MapElement
    __destinations: DestinationSet
    __map: SourceMap

    def __init__(self: _T, source: MapElement) -> None:
        """Construct a BitMap object.

        :param source: The source element.
        """
        self.__source = source
        self.__destinations = set()

        # Indexed by source bit ranges. Each source bit range entry contains the
        # destination object and destination bit range it is mapped to.
        self.__map = collections.OrderedDict()

    @property
    def destinations(self: _T) -> DestinationSet:
        return self.__destinations

    @property
    def destination_intervals(self: _T) -> IntervalMap:
        """Map source intervals to destination intervals, one-to-one.

        :return: dict mapping
        """
        intervals: IntervalMap = dict()
        for source_range, destination_data in self.__map.items():
            intervals[source_range] = destination_data["interval"]

        return intervals

    @property
    def interval_map(self: _T) -> SourceMap:
        return self.__map

    @property
    def source(self: _T) -> MapElement:
        return self.__source

    @property
    def source_intervals(self: _T) -> IntervalSet:
        """
        :return: set of source intervals.
        """
        intervals: IntervalSet = set()
        for source_range, destination_data in self.__map.items():
            intervals.add(source_range)

        return intervals

    def add_reciprocal_map(
        self: _T,
        source_bit_range: BitRange,
        destination_bit_range: BitRange,
        destination: MapElement,
    ) -> None:
        """Map bit intervals back to the destination element.

        When creating a reciprocal mapping between elements (eg register <->
        field) this method is used to apply the map to the destination element.

        The parameter names are defined with respect to the other side of the
        mapping. So if the register is where the reciprocal map is being applied
        from, then the parameters of this method are as seen by the field (the
        destination object is the register).

        :param source_bit_range:
        :param destination_bit_range:
        :param destination:
        """

        # Notation has reversed here, but keep in mind that we are talking about
        # the other (remote/destination) end of the reciprocal map.
        self.__validate_bit_range(
            source_bit_range, self.__source, "destination"
        )
        self.__validate_bit_range(destination_bit_range, destination, "source")

        try:
            self.__validate_source_overlaps(source_bit_range)
        except SourceIntervalError as e:
            raise DestinationIntervalError(
                "Specifed destination interval overlaps existing destination "
                "intervals, {0}: {1}".format(
                    self.__source.canonical_id, source_bit_range.value
                )
            ) from e

        # Assume that length checking of source & destination ranges has been
        # done by map_bits.

        # Passed all the validation so preserve the mapping
        self.__add_elements(
            source_bit_range, destination_bit_range, destination
        )

    def map_bits(
        self: _T,
        source_bit_range: BitRange,
        destination_bit_range: BitRange,
        destination: MapElement,
    ) -> None:
        self.__validate_bit_range(source_bit_range, self.__source, "source")
        self.__validate_bit_range(
            destination_bit_range, destination, "destination"
        )

        self.__validate_source_overlaps(source_bit_range)

        if source_bit_range.number_bits != destination_bit_range.number_bits:
            raise ConfigurationError(
                "Mismatched bit range sizes, {0} (source), {1} "
                "(destination)".format(
                    source_bit_range.number_bits,
                    destination_bit_range.number_bits,
                )
            )
        # The destination is assumed to do it's own validation of the
        # destination interval.
        destination.bit_map.add_reciprocal_map(
            destination_bit_range, source_bit_range, self.__source
        )

        # Passed all the validation so preserve the mapping
        self.__add_elements(
            source_bit_range, destination_bit_range, destination
        )

    def __add_elements(
        self: _T,
        source_bit_range: BitRange,
        destination_bit_range: BitRange,
        destination: MapElement,
    ) -> None:
        self.__map[source_bit_range] = {
            "interval": destination_bit_range,
            "destination": destination,
        }
        self.__destinations.add(destination)

    @staticmethod
    def __validate_bit_range(
        bit_range: BitRange, element: MapElement, range_text: str
    ) -> None:
        """
        Check if the specified range has the appropriate properties against the
        specified element.

        :param bit_range: :param element: :param range_text: 'source' |
        'destination' :return:
        """
        assert range_text in ["source", "destination"]

        if not isinstance(bit_range, BitRange):
            raise RuntimeError(
                "Incorrect bits type for {1}, {0}".format(
                    type(bit_range), range_text
                )
            )

        expected_size = element.size_bits
        if bit_range.number_bits > expected_size:
            raise RuntimeError(
                "Range {2} cannot exceed size, {0} (range), {1} (size)".format(
                    bit_range.number_bits, expected_size, range_text
                )
            )

    def __validate_source_overlaps(
        self: _T, source_bit_range: BitRange
    ) -> None:
        """
        Check if a specified range overlaps any existing ranges in the mapping.

        :param source_bit_range:
        :return:
        """
        any_overlaps = False
        overlaps_intervals = list()
        for this_source_range, destination_data in self.__map.items():
            # Do not fail on identical intevals because this implies an over-
            # write, not an error.
            if source_bit_range != this_source_range:
                this_overlap = is_overlap(source_bit_range, this_source_range)
                any_overlaps |= this_overlap

                if this_overlap:
                    overlaps_intervals.append(
                        "{0}".format(this_source_range.value)
                    )

        if any_overlaps:
            raise SourceIntervalError(
                "Specifed source interval overlaps existing source intervals, "
                "{0}: {1}, {2}".format(
                    self.__source.canonical_id,
                    source_bit_range.value,
                    overlaps_intervals,
                )
            )

    def remove_destination(
        self: _T,
        destination: typing.Optional[MapElement] = None,
        interval: typing.Optional[IntervalArg] = None,
    ) -> None:
        """
        Remove a mapping related to a destination.

        :param destination: (optional) Destination object to be removed. All
        interval mappings to the destination object will be removed. :param
        interval: (optional) Interval to be removed.

        :return:
        """
        assert not ((destination is None) and (interval is None))

        if interval is None:
            assert destination is not None
            self.__remove_destination_object(destination)

            # The source is a destination on the other side of the mapping so
            # make sure the other end is cleaned up.
            destination.bit_map._remove_reciprocal_map(self.__source)
        else:
            assert (destination is not None) and (interval is not None)

            source_interval = self.__remove_destination_interval(
                destination, interval
            )

            # The source is a destination on the other side of the mapping so
            # make sure the other end is cleaned up.
            destination.bit_map._remove_reciprocal_map(
                self.__source, source_interval
            )

    def __remove_destination_object(self: _T, destination: MapElement) -> None:
        # destination is not None
        assert destination is not None

        try:
            self.__destinations.remove(destination)

            # find every source interval mapped to destination and remove it
            # from the mapping.
            mapped_source_intervals = [
                k
                for k, v in self.__map.items()
                if v["destination"] == destination
            ]
            for source_bit_range in mapped_source_intervals:
                del self.__map[source_bit_range]
        except KeyError as e:
            raise ConfigurationError(
                "Specified destination does not exist in bit map and cannot be "
                "removed, {0}".format(destination.id)
            ) from e

    def __remove_destination_interval(
        self: _T, destination: MapElement, interval: IntervalArg
    ) -> BitRange:
        if destination not in self.__destinations:
            raise ConfigurationError(
                "Specified destination does not exist in bit map so cannot "
                "remove interval, {0}".format(destination.id)
            )

        mapped_source_intervals = [
            k
            for k, v in self.__map.items()
            if (v["destination"] == destination) and (v["interval"] == interval)
        ]

        if len(mapped_source_intervals) != 0:
            assert len(mapped_source_intervals) == 1

            for source_bit_range in mapped_source_intervals:
                del self.__map[source_bit_range]
        else:
            raise ConfigurationError(
                "Specified destination interval does not exist in bit map and "
                "cannot be removed, {0}, {1}".format(destination.id, interval)
            )

        return mapped_source_intervals[0]

    def _remove_reciprocal_map(
        self: _T,
        destination: typing.Optional[MapElement] = None,
        interval: typing.Optional[IntervalArg] = None,
    ) -> None:
        """
        Remove the specified object or range from the reciprocal mapping.

        Should only be used BitMap to BitMap, not publicly by users.

        :param destination:
        :param interval:
        :return:
        """
        assert not ((destination is None) and (interval is None))

        if interval is None:
            assert destination is not None
            self.__remove_destination_object(destination)
        else:
            assert (destination is not None) and (interval is not None)

            self.__remove_destination_interval(destination, interval)

    def remove_source(self: _T, interval: ContainerValue) -> None:
        assert interval is not None

        if interval == self.__source:
            raise ConfigurationError(
                "Cannot remove source from bit map, {0}".format(
                    self.__source.canonical_id
                )
            )

        destination = self.__remove_source_interval(interval)

        # The source is a destination on the other side of the mapping so make
        # sure the other end is cleaned up.
        destination.bit_map._remove_reciprocal_map(self.__source, interval)

    def __remove_source_interval(
        self: _T, interval: ContainerValue
    ) -> MapElement:
        range_key = BitRange(interval)
        destination_object = self.__map[range_key]["destination"]

        del self.__map[range_key]

        return destination_object

    def to_yaml_data(self: _T) -> dict:
        yaml_data = rye.parameter("bitmap", dict())

        def construct_destination_intervals_mapping() -> None:
            nonlocal self, yaml_data

            mapping_data = list()
            for source_range, destination_data in self.__map.items():
                source_range_data = source_range.to_yaml_data()
                destination_range_data = destination_data[
                    "interval"
                ].to_yaml_data()

                destination = destination_data["destination"]
                # FR-7: prefer the destination's structured_name once it
                # has one (task 19); fall back to canonical_id for a
                # destination that hasn't been migrated yet (mirrors
                # Field.parent's own fallback, task 18).
                destination_structured_name = destination.structured_name
                destination_id = (
                    str(destination_structured_name)
                    if destination_structured_name is not None
                    else destination.canonical_id
                )

                interval_data = {
                    "source": source_range_data["range"],
                    "destination": destination_range_data["range"],
                    "destinationId": destination_id,
                }
                mapping_data.append(interval_data)

            yaml_data[self.__key_name] = mapping_data

        construct_destination_intervals_mapping()

        return yaml_data
