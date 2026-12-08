#
# Copyright 2026 Russell Smiley
# SPDX-License-Identifier: MIT
#
"""A failed Register.add_field of a new global field leaves no trace of itself.

A global field another register adds during it is kept, and its index is never
reissued.
"""

import re
import typing

import pytest

import registermap.core.elements.register._register as register_module
from registermap.core import RegisterMap
from registermap.core.bits._bitmap import SourceIntervalError
from registermap.core.elements.field import Field
from registermap.core.elements.module import Module
from registermap.core.elements.register import Register, RegisterInstance
from registermap.core.io_model import StructuredName
from registermap.core.memory import MemoryConfiguration
from registermap.core.observer import SizeChangeObserver
from registermap.core.set import SetCollection
from registermap.exceptions import ConfigurationError, ConstraintError


class _Rejection(Exception):
    """Sentinel raised by a size observer to reject a register size."""


class _InnerRejection(Exception):
    """Sentinel raised to reject a nested add on another register."""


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

    def __init__(
        self,
        register: Register,
        error: typing.Type[Exception] = _Rejection,
    ) -> None:
        super().__init__(register)
        self.__error = error

    def review_size_change(self) -> None:
        super().review_size_change()

        if len(self.sizes) == 1:
            raise self.__error()


class _RejectAlways(_RecordSizes):
    """Record each notified register size and reject every one."""

    def __init__(self, register: Register) -> None:
        super().__init__(register)
        self.raised: typing.List[_Rejection] = []

    def review_size_change(self) -> None:
        super().review_size_change()

        self.raised.append(_Rejection())
        raise self.raised[-1]


class _OnFirstSizeChange:
    """Run an action during the first size notification of a register."""

    def __init__(
        self, register: Register, action: typing.Callable[[], None]
    ) -> None:
        self.__action: typing.Optional[typing.Callable[[], None]] = action
        register.size_change_notifier.add_observer(SizeChangeObserver(self))

    def review_size_change(self) -> None:
        action, self.__action = self.__action, None
        if action is not None:
            action()


# Each of the following attempts a growing add of a new global field that fails
# for a different reason, asserting that the cause reaches the caller. They are
# interchangeable parametrize values, so all share one signature although only
# _mapping_raises uses monkeypatch.


def _add_global(register: Register) -> None:
    register.add_field("f", (8, 15), (8, 15), is_global=True)


def _observer_rejects(
    register: Register, monkeypatch: pytest.MonkeyPatch
) -> None:
    _RejectOnce(register)

    with pytest.raises(_Rejection):
        _add_global(register)


def _mapping_raises(
    register: Register, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Fail in map_bits, after the size observers have heard the growth."""

    def fail(*args: typing.Any) -> None:
        raise _MapFailure()

    with monkeypatch.context() as patch:
        patch.setattr(register.bit_map, "map_bits", fail)

        with pytest.raises(_MapFailure):
            _add_global(register)


def _bits_overlap(register: Register, monkeypatch: pytest.MonkeyPatch) -> None:
    """
    Partly overlap the register bits of field "a". The register is the source
    of its bit map, so map_bits rejects the source interval, after the size
    observers have heard the growth.
    """
    with pytest.raises(SourceIntervalError):
        register.add_field("f", (4, 11), (0, 7), is_global=True)


def _fixed_size_exceeded(
    register: Register, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Exceed the register's own fixed size, which stays applied."""
    register["constraints"]["fixedSizeMemoryUnits"] = 1

    with pytest.raises(ConstraintError):
        _add_global(register)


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


def _make_register(
    memory: MemoryConfiguration,
    set_collection: SetCollection,
    structured_name: str,
) -> Register:
    """An 8 bit register holding one local field."""
    this_register = Register(memory, set_collection)
    this_register["name"] = structured_name.replace(".", "_")
    this_register._assign_structured_name(StructuredName(structured_name))
    this_register.add_field("a", (0, 7), (0, 7))

    return this_register


@pytest.fixture
def register(
    memory: MemoryConfiguration, set_collection: SetCollection
) -> Register:
    """
    An 8 bit register holding one local field, in a collection that has already
    issued the global name "m0", so a counter reset to zero is not a restore.
    """
    earlier = _make_register(memory, set_collection, "m9.r0")
    earlier.add_field("z", (8, 15), (0, 7), is_global=True)

    return _make_register(memory, set_collection, "m9.r1")


@pytest.fixture
def other(
    register: Register,
    memory: MemoryConfiguration,
    set_collection: SetCollection,
) -> Register:
    """A second register sharing the first one's set collection."""
    return _make_register(memory, set_collection, "m9.r2")


def _global_names_of_next_two_adds(register: Register) -> typing.List[str]:
    """Add two more global fields above anything the tests map."""
    first = register.add_field("x", (32, 39), (0, 7), is_global=True)
    second = register.add_field("y", (40, 47), (0, 7), is_global=True)

    return [str(first.structured_name), str(second.structured_name)]


def _record_created_fields(
    monkeypatch: pytest.MonkeyPatch,
) -> typing.List[Field]:
    """
    Capture each field as add_field constructs it, because a failed one is
    unreachable through the register afterwards.
    """
    created: typing.List[Field] = []

    class RecordedField(Field):
        def __init__(self, parent: typing.Any = None) -> None:
            super().__init__(parent=parent)
            created.append(self)

    monkeypatch.setattr(register_module, "Field", RecordedField)

    return created


@pytest.mark.parametrize("fail_add", _ALL_FAILURES)
class TestFailedAddOfNewGlobalField:
    def test_global_field_counter_is_restored(
        self,
        register: Register,
        set_collection: SetCollection,
        monkeypatch: pytest.MonkeyPatch,
        fail_add: _FailAdd,
    ) -> None:
        fail_add(register, monkeypatch)

        assert set_collection.next_module_global_field_index == 1

    def test_next_global_add_gets_the_unused_name(
        self,
        register: Register,
        monkeypatch: pytest.MonkeyPatch,
        fail_add: _FailAdd,
    ) -> None:
        fail_add(register, monkeypatch)
        # Make room where the failure left a smaller fixed size applied.
        register["constraints"]["fixedSizeMemoryUnits"] = 3

        field = register.add_field("g", (16, 23), (0, 7), is_global=True)

        assert str(field.structured_name) == "m1"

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
        """Characterization."""
        fail_add(register, monkeypatch)

        assert register.size_bits == 8

    def test_local_next_field_index_is_unchanged(
        self,
        register: Register,
        monkeypatch: pytest.MonkeyPatch,
        fail_add: _FailAdd,
    ) -> None:
        """Characterization: a global field never draws a local index."""
        # Held from before the add: reading register.data again would re-run
        # the mirror and hide a restore that forgot to.
        mirror = register.data

        fail_add(register, monkeypatch)

        assert mirror.next_field_index == 1

    def test_field_set_is_unchanged(
        self,
        register: Register,
        set_collection: SetCollection,
        monkeypatch: pytest.MonkeyPatch,
        fail_add: _FailAdd,
    ) -> None:
        """Characterization."""
        fields_before = list(set_collection.field_set)

        fail_add(register, monkeypatch)

        assert list(set_collection.field_set) == fields_before

    def test_field_does_not_exist_on_register(
        self,
        register: Register,
        monkeypatch: pytest.MonkeyPatch,
        fail_add: _FailAdd,
    ) -> None:
        """Characterization."""
        fail_add(register, monkeypatch)

        assert not register.field_exists("f")

    def test_register_data_fields_are_unchanged(
        self,
        register: Register,
        monkeypatch: pytest.MonkeyPatch,
        fail_add: _FailAdd,
    ) -> None:
        """Characterization."""
        fail_add(register, monkeypatch)

        assert [x.field.name for x in register.data.bit_fields] == ["a"]

    def test_bit_map_is_unchanged(
        self,
        register: Register,
        monkeypatch: pytest.MonkeyPatch,
        fail_add: _FailAdd,
    ) -> None:
        """Characterization."""
        intervals_before = list(register.bit_map.interval_map)
        destinations_before = list(register.bit_map.destinations)

        fail_add(register, monkeypatch)

        assert list(register.bit_map.interval_map) == intervals_before
        assert list(register.bit_map.destinations) == destinations_before

    def test_register_is_not_subscribed_to_failed_field(
        self,
        register: Register,
        monkeypatch: pytest.MonkeyPatch,
        fail_add: _FailAdd,
    ) -> None:
        """Characterization."""
        created = _record_created_fields(monkeypatch)

        fail_add(register, monkeypatch)

        assert created[0].size_change_notifier.observers == []


@pytest.mark.parametrize("fail_add", _RIPPLE_FAILURES)
class TestFailedGlobalAddAfterSizeRipple:
    def test_size_observers_see_grown_then_restored_size(
        self,
        register: Register,
        monkeypatch: pytest.MonkeyPatch,
        fail_add: _FailAdd,
    ) -> None:
        """Characterization."""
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
        """Characterization."""
        instance = RegisterInstance(
            memory, register=register, set_collection=set_collection
        )
        register["constraints"]["fixedAddress"] = 0x10
        instance.review_address_change()

        fail_add(register, monkeypatch)

        assert instance.end_address == 0x10


class TestRenotificationAfterFailedGlobalAdd:
    def test_later_observer_hears_restored_size_when_earlier_one_raises(
        self, register: Register
    ) -> None:
        """Characterization."""
        rejecting = _RejectAlways(register)
        recording = _RecordSizes(register)

        with pytest.raises(_Rejection) as caught:
            _add_global(register)

        assert recording.sizes == [8]
        assert caught.value is rejecting.raised[0]


class TestRetryAfterRejectedAddOfNewGlobalField:
    def test_retry_creates_a_new_field_from_its_own_arguments(
        self,
        register: Register,
        set_collection: SetCollection,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        _observer_rejects(register, monkeypatch)

        field = register.add_field("f", (8, 15), (0, 7), is_global=True)

        assert set_collection.field_set.find("f") == {field}
        assert field["global"]
        assert field["size"] == 8
        assert register.size_bits == 16
        assert str(field.structured_name) == "m1"


class TestNestedGlobalAddOnAnotherRegister:
    """
    The outer add is allocated "m1" and the nested add on the other register
    "m2". The counter must not be rewound over the surviving inner field.
    """

    @staticmethod
    def __fail_outer_after_inner_add(
        register: Register, other: Register
    ) -> typing.List[Field]:
        inner: typing.List[Field] = []

        def add_inner_then_reject() -> None:
            inner.append(
                other.add_field("inner", (8, 15), (0, 7), is_global=True)
            )
            raise _Rejection()

        _OnFirstSizeChange(register, add_inner_then_reject)

        with pytest.raises(_Rejection):
            _add_global(register)

        return inner

    def test_counter_is_not_rewound(
        self,
        register: Register,
        other: Register,
        set_collection: SetCollection,
    ) -> None:
        """Characterization: guards against an unconditional rewind."""
        self.__fail_outer_after_inner_add(register, other)

        assert set_collection.next_module_global_field_index == 3

    def test_inner_field_survives(
        self,
        register: Register,
        other: Register,
        set_collection: SetCollection,
    ) -> None:
        """Characterization."""
        inner = self.__fail_outer_after_inner_add(register, other)

        assert set_collection.field_set.find("inner") == {inner[0]}
        assert other.field_exists("inner")
        assert other.size_bits == 16
        assert str(inner[0].structured_name) == "m2"

    def test_later_adds_never_reissue_the_inner_name(
        self, register: Register, other: Register
    ) -> None:
        """Characterization: guards against an unconditional rewind."""
        self.__fail_outer_after_inner_add(register, other)

        assert _global_names_of_next_two_adds(register) == ["m3", "m4"]


def _reject_inner_add(other: Register) -> None:
    """Attempt a global add on the other register that is rolled back."""
    _RejectOnce(other, _InnerRejection)

    with pytest.raises(_InnerRejection):
        other.add_field("inner", (8, 15), (0, 7), is_global=True)


class TestRejectedNestedGlobalAddOnAnotherRegister:
    def test_counter_is_restored_when_outer_add_then_fails(
        self,
        register: Register,
        other: Register,
        set_collection: SetCollection,
    ) -> None:
        def reject_inner_then_outer() -> None:
            _reject_inner_add(other)
            raise _Rejection()

        _OnFirstSizeChange(register, reject_inner_then_outer)

        with pytest.raises(_Rejection):
            _add_global(register)

        assert set_collection.next_module_global_field_index == 1

    def test_counter_is_restored_when_inner_rejection_propagates(
        self,
        register: Register,
        other: Register,
        set_collection: SetCollection,
    ) -> None:
        _RejectOnce(other, _InnerRejection)

        def add_inner() -> None:
            other.add_field("inner", (8, 15), (0, 7), is_global=True)

        _OnFirstSizeChange(register, add_inner)

        with pytest.raises(_InnerRejection):
            _add_global(register)

        assert set_collection.next_module_global_field_index == 1

    def test_only_outer_name_is_used_when_outer_add_succeeds(
        self,
        register: Register,
        other: Register,
        set_collection: SetCollection,
    ) -> None:
        _OnFirstSizeChange(register, lambda: _reject_inner_add(other))

        _add_global(register)

        assert set_collection.next_module_global_field_index == 2


class TestFailedLocalAddWithNestedGlobalAdd:
    def test_counter_stays_where_the_inner_add_put_it(
        self,
        register: Register,
        other: Register,
        set_collection: SetCollection,
    ) -> None:
        """
        Characterization: rolling back a local add leaves the global counter
        alone.
        """

        def add_inner_then_reject() -> None:
            other.add_field("inner", (8, 15), (0, 7), is_global=True)
            raise _Rejection()

        _OnFirstSizeChange(register, add_inner_then_reject)

        with pytest.raises(_Rejection):
            register.add_field("f", (8, 15), (8, 15))

        assert set_collection.next_module_global_field_index == 2
        assert _global_names_of_next_two_adds(register) == ["m2", "m3"]


class TestRejectedGlobalAddInARegisterMap:
    def test_saved_map_is_unchanged(self) -> None:
        register_map = RegisterMap()
        module = register_map.add_module("m")
        register = module.add_register("r")
        register.add_field("a", (0, 7), (0, 7))
        module["constraints"]["fixedSizeMemoryUnits"] = 1
        data_before = register_map.to_yaml_data()

        with pytest.raises(ConstraintError):
            register.add_field("f", (8, 15), (8, 15), is_global=True)

        assert register_map.to_yaml_data() == data_before


def _add_g(register: Register, is_global: bool = True) -> Field:
    return register.add_field("g", (8, 15), (0, 7), is_global=is_global)


def _add_g_during_notification(
    register: Register, other: Register, is_global: bool = True
) -> typing.List[Field]:
    """Add "g" on the other register while the first one is growing."""
    inner: typing.List[Field] = []
    _OnFirstSizeChange(
        register, lambda: inner.append(_add_g(other, is_global=is_global))
    )

    return inner


def _outer_add_after_inner_took_the_name(
    register: Register, other: Register
) -> Field:
    """
    Run an outer global add of "g" that a nested one beats to the name,
    expecting the name clash rejection. Return the inner field.
    """
    inner = _add_g_during_notification(register, other)

    with pytest.raises(ConfigurationError, match="global field g already"):
        _add_g(register)

    return inner[0]


class TestGlobalNameTakenDuringNewGlobalAdd:
    """
    A size observer adds global "g" on another register while an outer new
    global add of "g" is still running. The outer add is allocated "m1" and the
    inner one "m2".
    """

    def test_outer_add_is_rejected_naming_field_and_register(
        self, register: Register, other: Register
    ) -> None:
        _add_g_during_notification(register, other)

        with pytest.raises(ConfigurationError) as caught:
            _add_g(register)

        assert "m9_r1" in str(caught.value)
        assert re.search(r"\bg\b", str(caught.value))

    def test_outer_bits_are_never_mapped(
        self,
        register: Register,
        other: Register,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Rollback does not unmap, so the check must precede map_bits."""
        mapped: typing.List[typing.Any] = []
        map_bits = register.bit_map.map_bits

        def record(*args: typing.Any) -> None:
            mapped.append(args)
            map_bits(*args)

        monkeypatch.setattr(register.bit_map, "map_bits", record)

        _outer_add_after_inner_took_the_name(register, other)

        assert mapped == []
        assert [x["name"] for x in register.bit_map.destinations] == ["a"]

    def test_outer_register_size_is_restored(
        self, register: Register, other: Register
    ) -> None:
        _outer_add_after_inner_took_the_name(register, other)

        assert register.size_bits == 8

    def test_outer_register_fields_are_unchanged(
        self, register: Register, other: Register
    ) -> None:
        _outer_add_after_inner_took_the_name(register, other)

        assert not register.field_exists("g")
        assert [x.field.name for x in register.data.bit_fields] == ["a"]
        assert register.data.next_field_index == 1

    def test_only_the_inner_field_is_in_the_field_set(
        self,
        register: Register,
        other: Register,
        set_collection: SetCollection,
    ) -> None:
        inner = _outer_add_after_inner_took_the_name(register, other)

        assert set_collection.field_set.find("g") == {inner}

    def test_outer_register_is_not_subscribed_to_rejected_field(
        self,
        register: Register,
        other: Register,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        created = _record_created_fields(monkeypatch)

        _outer_add_after_inner_took_the_name(register, other)

        # The outer field is built before the observers run, so it is first.
        assert created[0].size_change_notifier.observers == []

    def test_size_observers_see_grown_then_restored_size(
        self, register: Register, other: Register
    ) -> None:
        observer = _RecordSizes(register)

        _outer_add_after_inner_took_the_name(register, other)

        assert observer.sizes == [16, 8]

    def test_inner_field_survives(
        self, register: Register, other: Register
    ) -> None:
        """Characterization."""
        inner = _outer_add_after_inner_took_the_name(register, other)

        assert other.field_exists("g")
        assert other.size_bits == 16
        assert str(inner.structured_name) == "m2"

    def test_counter_is_not_rewound(
        self,
        register: Register,
        other: Register,
        set_collection: SetCollection,
    ) -> None:
        """Characterization: guards against an unconditional rewind."""
        _outer_add_after_inner_took_the_name(register, other)

        assert set_collection.next_module_global_field_index == 3

    def test_later_global_add_links_to_the_inner_field(
        self, register: Register, other: Register
    ) -> None:
        inner = _outer_add_after_inner_took_the_name(register, other)

        assert _add_g(register) is inner


class _RejectedMapState(typing.NamedTuple):
    register_map: RegisterMap
    outer: Register
    inner_module: Module
    inner_field: Field


class TestGlobalNameTakenDuringNewGlobalAddInARegisterMap:
    """The two registers are in different modules of one map."""

    @pytest.fixture
    def rejected(self) -> _RejectedMapState:
        register_map = RegisterMap()
        modules = [register_map.add_module(x) for x in ["first", "second"]]
        registers = [x.add_register("r") for x in modules]
        for this_register in registers:
            this_register.add_field("a", (0, 7), (0, 7))

        inner = _outer_add_after_inner_took_the_name(*registers)

        return _RejectedMapState(register_map, registers[0], modules[1], inner)

    def test_outer_register_and_next_module_are_restored(
        self, rejected: _RejectedMapState
    ) -> None:
        assert rejected.outer.size_bits == 8
        assert rejected.inner_module.base_address == 1

    def test_saved_map_holds_one_global_field_of_the_name(
        self, rejected: _RejectedMapState
    ) -> None:
        saved = rejected.register_map.to_yaml_data()

        loaded = RegisterMap.from_yaml_data(saved)

        assert len(loaded.set_collection.field_set.find("g")) == 1

    def test_save_load_round_trips(self, rejected: _RejectedMapState) -> None:
        """Characterization."""
        saved = rejected.register_map.to_yaml_data()

        loaded = RegisterMap.from_yaml_data(saved)

        assert loaded.to_yaml_data() == saved

    def test_later_global_add_links_to_the_inner_field(
        self, rejected: _RejectedMapState
    ) -> None:
        assert _add_g(rejected.outer) is rejected.inner_field


class TestNestedAddOfTheSameNameThatDoesNotClash:
    """Only a new global add can clash, and only with another global field."""

    def test_nested_local_field_does_not_reject_outer_global_add(
        self,
        register: Register,
        other: Register,
        set_collection: SetCollection,
    ) -> None:
        """Characterization."""
        inner = _add_g_during_notification(register, other, is_global=False)

        field = _add_g(register)

        assert set_collection.field_set.find("g") == {field, inner[0]}
        assert register.field_exists("g")

    def test_nested_global_field_does_not_reject_outer_local_add(
        self,
        register: Register,
        other: Register,
        set_collection: SetCollection,
    ) -> None:
        """Characterization."""
        inner = _add_g_during_notification(register, other)

        field = _add_g(register, is_global=False)

        assert set_collection.field_set.find("g") == {field, inner[0]}
        assert register.field_exists("g")
