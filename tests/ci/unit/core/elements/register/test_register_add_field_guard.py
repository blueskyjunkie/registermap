#
# Copyright 2026 Russell Smiley
# SPDX-License-Identifier: MIT
#
"""Register.add_field blocks its own size review while it is in progress."""

import typing

import pytest

from registermap.core.elements.register import Register
from registermap.core.memory import MemoryConfiguration
from registermap.core.observer import SizeChangeObserver
from registermap.core.set import SetCollection


class _MappingFailure(Exception):
    """Sentinel raised in place of, or just before, bit mapping."""


class _SizeRecorder:
    """Record the register size seen at each size notification."""

    def __init__(self, register: Register) -> None:
        self.__register = register
        self.sizes: typing.List[int] = []
        register.size_change_notifier.add_observer(SizeChangeObserver(self))

    def review_size_change(self) -> None:
        self.sizes.append(self.__register.size_bits)


@pytest.fixture
def register() -> Register:
    this_register = Register(MemoryConfiguration(), SetCollection())
    this_register["name"] = "r"

    return this_register


def _review_during_add(
    register: Register, monkeypatch: pytest.MonkeyPatch
) -> typing.Tuple[int, typing.List[int]]:
    """Request a size review at the point add_field is about to map bits.

    The add is abandoned there with a sentinel, so that what the review did is
    observed independently of whether mapping would then succeed.

    Returns:
        The register size after the review, and the sizes notified by it.
    """
    recorder = _SizeRecorder(register)
    sizes_after_review: typing.List[int] = []
    notified_by_review: typing.List[int] = []

    def review_instead_of_map(*args: typing.Any) -> None:
        number_notified = len(recorder.sizes)
        register.review_size_change()
        sizes_after_review.append(register.size_bits)
        notified_by_review.extend(recorder.sizes[number_notified:])

        raise _MappingFailure()

    monkeypatch.setattr(register.bit_map, "map_bits", review_instead_of_map)

    with pytest.raises(_MappingFailure):
        register.add_field("f", (8, 15), (8, 15))

    return sizes_after_review[0], notified_by_review


class TestAddFieldSizeGuard:
    def test_remapped_field_keeps_grown_register_size(
        self, register: Register
    ) -> None:
        register.add_field("f", (0, 7), (0, 7))

        register.add_field("f", (8, 15), (8, 15))

        assert register.size_bits == 16

    def test_size_review_during_add_keeps_grown_size(
        self, register: Register, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        size_after_review, _ = _review_during_add(register, monkeypatch)

        assert size_after_review == 16

    def test_size_review_during_add_does_not_notify(
        self, register: Register, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _, notified_by_review = _review_during_add(register, monkeypatch)

        assert notified_by_review == []

    def test_first_field_above_gap_keeps_grown_size(
        self, register: Register
    ) -> None:
        """Characterization: add_field ends without a final size review."""
        register.add_field("f", (8, 15), (8, 15))

        assert register.size_bits == 16

    def test_size_review_applies_after_successful_add(
        self, register: Register
    ) -> None:
        """Characterization: no size review stays blocked after an add."""
        register.add_field("f", (0, 7), (0, 7))

        register["constraints"]["fixedSizeMemoryUnits"] = 4

        assert register.size_bits == 4 * register.memory.memory_unit_bits

    def test_size_review_applies_after_failed_add(
        self, register: Register, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Characterization: no size review stays blocked after a failure."""

        def fail(*args: typing.Any) -> None:
            raise _MappingFailure()

        with monkeypatch.context() as patch:
            patch.setattr(register.bit_map, "map_bits", fail)

            with pytest.raises(_MappingFailure):
                register.add_field("f", (0, 15), (0, 15))

        register["constraints"]["fixedSizeMemoryUnits"] = 4

        assert register.size_bits == 4 * register.memory.memory_unit_bits

    def test_growing_add_notifies_final_size_once(
        self, register: Register
    ) -> None:
        """Characterization: pins growth notification of a new field."""
        recorder = _SizeRecorder(register)

        register.add_field("f", (8, 15), (8, 15))

        assert recorder.sizes == [16]

    def test_non_growing_add_does_not_notify(self, register: Register) -> None:
        """Characterization: pins silence when the size is unchanged."""
        recorder = _SizeRecorder(register)

        register.add_field("f", (0, 3), (0, 3))

        assert recorder.sizes == []

    def test_growing_remap_notifies_final_size_once(
        self, register: Register
    ) -> None:
        register.add_field("f", (0, 7), (0, 7))
        recorder = _SizeRecorder(register)

        register.add_field("f", (8, 15), (8, 15))

        assert recorder.sizes == [16]
