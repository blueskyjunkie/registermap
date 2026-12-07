#
# Copyright 2026 Russell Smiley
# SPDX-License-Identifier: MIT
#
"""add_field on a register whose add_field is still running is rejected."""

import typing

import pytest

from registermap.core.elements.register import Register, RegisterInstance
from registermap.core.io_model import StructuredName
from registermap.core.memory import MemoryConfiguration
from registermap.core.observer import SizeChangeObserver
from registermap.core.set import SetCollection
from registermap.exceptions import ConfigurationError


class _OnFirstSizeChange:
    """Run an action during the first size notification of a register."""

    def __init__(
        self, register: Register, action: typing.Callable[[], None]
    ) -> None:
        self.__action: typing.Optional[typing.Callable[[], None]] = action
        self.ran = False
        register.size_change_notifier.add_observer(SizeChangeObserver(self))

    def review_size_change(self) -> None:
        # One shot: a nested add that is wrongly accepted notifies again.
        action, self.__action = self.__action, None
        if action is not None:
            self.ran = True
            action()


class _RecordSizes:
    """Record each notified register size."""

    def __init__(self, register: Register) -> None:
        self.__register = register
        self.sizes: typing.List[int] = []
        register.size_change_notifier.add_observer(SizeChangeObserver(self))

    def review_size_change(self) -> None:
        self.sizes.append(self.__register.size_bits)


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
    """An 8 bit register holding the local field "a"."""
    this_register = Register(memory, set_collection)
    this_register["name"] = "ctrl"
    this_register._assign_structured_name(StructuredName("m0.r0"))
    this_register.add_field("a", (0, 7), (0, 7))

    return this_register


def _add_nested(target: typing.Any, name: str = "g") -> None:
    """A growing add that overlaps nothing, so only nesting can reject it."""
    target.add_field(name, (24, 31), (0, 7))


def _state(
    register: Register, set_collection: SetCollection
) -> typing.Tuple[typing.Any, ...]:
    return (
        register.size_bits,
        [x.field.name for x in register.data.bit_fields],
        list(register.bit_map.interval_map),
        list(register.bit_map.destinations),
        register.data.next_field_index,
        list(set_collection.field_set),
    )


# Each of the following sets up and returns a growing outer add, one for each
# path through add_field.

_OuterAdd = typing.Callable[[], typing.Any]


def _new_local(register: Register) -> _OuterAdd:
    return lambda: register.add_field("f", (8, 15), (8, 15))


def _new_global(register: Register) -> _OuterAdd:
    return lambda: register.add_field("f", (8, 15), (8, 15), is_global=True)


def _remap_local(register: Register) -> _OuterAdd:
    return lambda: register.add_field("a", (8, 15), (8, 15))


def _remap_global(register: Register) -> _OuterAdd:
    register.add_field("s", (8, 15), (0, 7), is_global=True)

    return lambda: register.add_field("s", (16, 23), (8, 15), is_global=True)


@pytest.mark.parametrize(
    "outer_path", [_new_local, _new_global, _remap_local, _remap_global]
)
class TestNestedAddFieldOnEachOuterPath:
    def test_nested_add_raises_and_changes_nothing(
        self,
        register: Register,
        set_collection: SetCollection,
        outer_path: typing.Callable[[Register], _OuterAdd],
    ) -> None:
        outer_add = outer_path(register)
        states: typing.List[typing.Tuple[typing.Any, ...]] = []

        def nested() -> None:
            states.append(_state(register, set_collection))
            with pytest.raises(ConfigurationError):
                _add_nested(register)
            states.append(_state(register, set_collection))

        observer = _OnFirstSizeChange(register, nested)

        outer_add()

        assert observer.ran
        assert states[1] == states[0]


class TestCaughtNestedAddField:
    def test_error_names_register_and_running_add_field(
        self, register: Register
    ) -> None:
        errors: typing.List[str] = []

        def nested() -> None:
            with pytest.raises(ConfigurationError) as caught:
                _add_nested(register)
            errors.append(str(caught.value))

        _OnFirstSizeChange(register, nested)

        register.add_field("f", (8, 15), (8, 15))

        assert "ctrl" in errors[0]
        assert "add_field" in errors[0]
        assert "already running" in errors[0]

    def test_outer_add_succeeds(
        self, register: Register, set_collection: SetCollection
    ) -> None:
        def nested() -> None:
            with pytest.raises(ConfigurationError):
                _add_nested(register)

        _OnFirstSizeChange(register, nested)

        field = register.add_field("f", (8, 15), (8, 15))

        assert register.size_bits == 16
        assert [x.field.name for x in register.data.bit_fields] == ["a", "f"]
        assert str(field.structured_name) == "m0.r0.f1"
        assert register.data.next_field_index == 2

    def test_second_nested_add_is_also_rejected(
        self, register: Register
    ) -> None:
        def nested() -> None:
            with pytest.raises(ConfigurationError):
                _add_nested(register, "g")
            with pytest.raises(ConfigurationError):
                _add_nested(register, "h")

        observer = _OnFirstSizeChange(register, nested)

        register.add_field("f", (8, 15), (8, 15))

        assert observer.ran

    def test_nested_add_through_register_instance_is_rejected(
        self,
        register: Register,
        memory: MemoryConfiguration,
        set_collection: SetCollection,
    ) -> None:
        instance = RegisterInstance(
            memory, register=register, set_collection=set_collection
        )

        def nested() -> None:
            with pytest.raises(ConfigurationError):
                _add_nested(instance)

        observer = _OnFirstSizeChange(register, nested)

        instance.add_field("f", (8, 15), (8, 15))

        assert observer.ran


class TestPropagatedNestedAddField:
    def test_outer_add_raises_and_rolls_back(
        self, register: Register, set_collection: SetCollection
    ) -> None:
        state_before = _state(register, set_collection)
        recorder = _RecordSizes(register)
        _OnFirstSizeChange(register, lambda: _add_nested(register))

        with pytest.raises(ConfigurationError):
            register.add_field("f", (8, 15), (8, 15))

        assert _state(register, set_collection) == state_before
        assert recorder.sizes == [16, 8]

    def test_register_accepts_add_field_afterwards(
        self, register: Register
    ) -> None:
        _OnFirstSizeChange(register, lambda: _add_nested(register))
        with pytest.raises(ConfigurationError):
            register.add_field("f", (8, 15), (8, 15))

        field = register.add_field("h", (8, 15), (0, 7))

        assert str(field.structured_name) == "m0.r0.f1"
        assert register.size_bits == 16
