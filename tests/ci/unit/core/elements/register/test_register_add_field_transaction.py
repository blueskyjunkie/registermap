#
# Copyright 2026 Russell Smiley
# SPDX-License-Identifier: MIT
#
"""A failed Register.add_field of a new local field leaves no trace."""

import typing

import pytest

import registermap.core.elements.register._register as register_module
from registermap.core.elements.field import Field
from registermap.core.elements.register import Register, RegisterInstance
from registermap.core.io_model import StructuredName
from registermap.core.memory import MemoryConfiguration
from registermap.core.observer import SizeChangeObserver
from registermap.core.set import SetCollection
from registermap.exceptions import ConfigurationError, ConstraintError


class _Rejection(Exception):
    """Sentinel raised by a size observer to reject a register size."""


class _MapFailure(Exception):
    """Sentinel raised in place of mapping the new field's bits."""


class _RecordSizes:
    """Record each notified register size."""

    def __init__(self, register: Register) -> None:
        self.__register = register
        self.sizes: typing.List[int] = []
        register.size_change_notifier.add_observer(SizeChangeObserver(self))

    def review_size_change(self) -> None:
        self.sizes.append(self.__register.size_bits)


class _RejectOnce(_RecordSizes):
    """Record each notified register size and reject only the first."""

    def review_size_change(self) -> None:
        super().review_size_change()

        if len(self.sizes) == 1:
            raise _Rejection()


class _RejectAlways(_RecordSizes):
    """Record each notified register size and reject every one."""

    def __init__(self, register: Register) -> None:
        super().__init__(register)
        self.raised: typing.List[_Rejection] = []

    def review_size_change(self) -> None:
        super().review_size_change()

        self.raised.append(_Rejection())
        raise self.raised[-1]


# Each of the following attempts a growing add of a new local field that fails
# for a different reason, asserting that the cause reaches the caller. They are
# interchangeable parametrize values, so all share one signature although only
# _mapping_raises uses monkeypatch.


def _observer_rejects(
    register: Register, monkeypatch: pytest.MonkeyPatch
) -> None:
    _RejectOnce(register)

    with pytest.raises(_Rejection):
        register.add_field("f", (8, 15), (8, 15))


def _mapping_raises(
    register: Register, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Fail in map_bits, after the size observers have heard the growth."""

    def fail(*args: typing.Any) -> None:
        raise _MapFailure()

    with monkeypatch.context() as patch:
        patch.setattr(register.bit_map, "map_bits", fail)

        with pytest.raises(_MapFailure):
            register.add_field("f", (8, 15), (8, 15))


def _bits_overlap(register: Register, monkeypatch: pytest.MonkeyPatch) -> None:
    """Overlap the register bits of field "a"."""
    with pytest.raises(ConfigurationError):
        register.add_field("f", (4, 11), (0, 7))


def _fixed_size_exceeded(
    register: Register, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Exceed the register's own fixed size, which stays applied."""
    register["constraints"]["fixedSizeMemoryUnits"] = 1

    with pytest.raises(ConstraintError):
        register.add_field("f", (8, 15), (8, 15))


_FailAdd = typing.Callable[[Register, pytest.MonkeyPatch], None]

# Failures raised after the size observers may have heard the grown size.
_RIPPLE_FAILURES = [_observer_rejects, _mapping_raises, _bits_overlap]
_ALL_FAILURES = _RIPPLE_FAILURES + [_fixed_size_exceeded]


@pytest.fixture
def memory() -> MemoryConfiguration:
    return MemoryConfiguration()


@pytest.fixture
def set_collection() -> SetCollection:
    return SetCollection()


@pytest.fixture
def register(
    memory: MemoryConfiguration, set_collection: SetCollection
) -> Register:
    """An 8 bit register holding one field, so there is state to preserve."""
    this_register = Register(memory, set_collection)
    this_register["name"] = "r"
    this_register._assign_structured_name(StructuredName("m0.r0"))
    this_register.add_field("a", (0, 7), (0, 7))

    return this_register


@pytest.mark.parametrize("fail_add", _ALL_FAILURES)
class TestFailedAddOfNewLocalField:
    def test_original_exception_propagates(
        self,
        register: Register,
        monkeypatch: pytest.MonkeyPatch,
        fail_add: _FailAdd,
    ) -> None:
        """Characterization: the cause of the failure reaches the caller."""
        fail_add(register, monkeypatch)

    def test_register_size_is_restored(
        self,
        register: Register,
        monkeypatch: pytest.MonkeyPatch,
        fail_add: _FailAdd,
    ) -> None:
        fail_add(register, monkeypatch)

        assert register.size_bits == 8

    def test_next_field_index_mirror_is_restored(
        self,
        register: Register,
        monkeypatch: pytest.MonkeyPatch,
        fail_add: _FailAdd,
    ) -> None:
        # Held from before the add: reading register.data again would re-run
        # the mirror and hide a restore that forgot to.
        mirror = register.data

        fail_add(register, monkeypatch)

        assert mirror.next_field_index == 1

    def test_next_add_gets_the_unused_field_index(
        self,
        register: Register,
        monkeypatch: pytest.MonkeyPatch,
        fail_add: _FailAdd,
    ) -> None:
        fail_add(register, monkeypatch)
        # Make room where the failure left a smaller fixed size applied.
        register["constraints"]["fixedSizeMemoryUnits"] = 3

        field = register.add_field("g", (16, 23), (0, 7))

        assert str(field.structured_name) == "m0.r0.f1"

    def test_global_field_counter_is_unchanged(
        self,
        register: Register,
        set_collection: SetCollection,
        monkeypatch: pytest.MonkeyPatch,
        fail_add: _FailAdd,
    ) -> None:
        """Characterization: a local field never draws a global index."""
        index_before = set_collection.next_module_global_field_index

        fail_add(register, monkeypatch)

        assert set_collection.next_module_global_field_index == index_before

    def test_field_set_is_unchanged(
        self,
        register: Register,
        set_collection: SetCollection,
        monkeypatch: pytest.MonkeyPatch,
        fail_add: _FailAdd,
    ) -> None:
        fields_before = list(set_collection.field_set)

        fail_add(register, monkeypatch)

        assert list(set_collection.field_set) == fields_before

    def test_field_does_not_exist_on_register(
        self,
        register: Register,
        monkeypatch: pytest.MonkeyPatch,
        fail_add: _FailAdd,
    ) -> None:
        fail_add(register, monkeypatch)

        assert not register.field_exists("f")

    def test_register_data_fields_are_unchanged(
        self,
        register: Register,
        monkeypatch: pytest.MonkeyPatch,
        fail_add: _FailAdd,
    ) -> None:
        fail_add(register, monkeypatch)

        assert [x.field.name for x in register.data.bit_fields] == ["a"]

    def test_bit_map_intervals_are_unchanged(
        self,
        register: Register,
        monkeypatch: pytest.MonkeyPatch,
        fail_add: _FailAdd,
    ) -> None:
        intervals_before = list(register.bit_map.interval_map)

        fail_add(register, monkeypatch)

        assert list(register.bit_map.interval_map) == intervals_before

    def test_bit_map_destinations_are_unchanged(
        self,
        register: Register,
        monkeypatch: pytest.MonkeyPatch,
        fail_add: _FailAdd,
    ) -> None:
        destinations_before = list(register.bit_map.destinations)

        fail_add(register, monkeypatch)

        assert list(register.bit_map.destinations) == destinations_before

    def test_register_is_not_subscribed_to_failed_field(
        self,
        register: Register,
        monkeypatch: pytest.MonkeyPatch,
        fail_add: _FailAdd,
    ) -> None:
        # The failed field is unreachable through the register afterwards, so
        # capture it as add_field constructs it.
        created: typing.List[Field] = []

        class RecordedField(Field):
            def __init__(self, parent: typing.Any = None) -> None:
                super().__init__(parent=parent)
                created.append(self)

        with monkeypatch.context() as patch:
            patch.setattr(register_module, "Field", RecordedField)

            fail_add(register, monkeypatch)

        assert created[0].size_change_notifier.observers == []


@pytest.mark.parametrize("fail_add", _RIPPLE_FAILURES)
class TestFailedAddAfterSizeRipple:
    def test_size_observers_see_grown_then_restored_size(
        self,
        register: Register,
        monkeypatch: pytest.MonkeyPatch,
        fail_add: _FailAdd,
    ) -> None:
        observer = _RecordSizes(register)

        fail_add(register, monkeypatch)

        assert observer.sizes == [16, 8]

    def test_instance_end_address_is_restored(
        self,
        register: Register,
        memory: MemoryConfiguration,
        set_collection: SetCollection,
        monkeypatch: pytest.MonkeyPatch,
        fail_add: _FailAdd,
    ) -> None:
        instance = RegisterInstance(
            memory, register=register, set_collection=set_collection
        )
        register["constraints"]["fixedAddress"] = 0x10
        instance.review_address_change()

        fail_add(register, monkeypatch)

        assert instance.end_address == 0x10


class TestRenotificationAfterFailedAdd:
    def test_later_observer_hears_restored_size_when_earlier_one_raises(
        self, register: Register
    ) -> None:
        # The forward notify aborts at the rejecting observer, so the recorder
        # only hears the re-notification, during which it is rejected again.
        rejecting = _RejectAlways(register)
        recording = _RecordSizes(register)

        with pytest.raises(_Rejection) as caught:
            register.add_field("f", (8, 15), (8, 15))

        assert recording.sizes == [8]
        assert caught.value is rejecting.raised[0]


class TestRetryAfterRejectedAddOfNewLocalField:
    def test_retry_creates_a_new_field_from_its_own_arguments(
        self,
        register: Register,
        set_collection: SetCollection,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        # Different field bits from the rejected attempt: a leftover field
        # would be re-mapped, keeping its 16 bit size.
        _observer_rejects(register, monkeypatch)

        field = register.add_field("f", (8, 15), (0, 7))

        assert set_collection.field_set.find("f") == {field}
        assert field["size"] == 8
        assert str(field.structured_name) == "m0.r0.f1"
        assert register.size_bits == 16
