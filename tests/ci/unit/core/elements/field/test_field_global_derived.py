#
# Copyright 2026 Russell Smiley
#
# This file is part of registerMap.
#
# registerMap is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# registerMap is distributed in the hope that it will be useful
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with registerMap.  If not, see <http://www.gnu.org/licenses/>.
#

"""Intentional-non-migration guard for a field's ``global`` flag.

specs/system/004-io-model-migration/ slice B9 (tasks.md task 4.1).

This module adds NO production code. It pins an intentional decision: a
field's ``global`` state stays a *derived view* of the field's live parent
-register linkage and is NOT migrated into the pydantic ``FieldData``
io_model as stored data -- the same call made for ``Register.is_global`` in
slice RN3.

Two halves, one per test class:

* ``TestFieldGlobalIsDerivedFromLiveParentLinkage`` -- ``field["global"]``
  is recomputed live from ``Field.parent`` (``__parent_register``) on every
  read, so it flips correctly as ``convert_to_global`` /
  ``convert_to_local`` re-point that linkage at runtime. Same shape as the
  ``*LegacyOmitGuard`` characterization classes in
  ``tests/ci/unit/core/io_model/test_bitmap.py`` /
  ``test_memory.py`` / ``test_register.py`` / ``test_constraints.py``;
  expected to pass, not a RED test.
* ``TestFieldDataHasNoGlobalField`` -- ``FieldData``
  (``registermap/core/io_model/_field.py``) has no ``global`` field and
  must never gain one; ``global`` is never emitted as a core serialized
  key.
"""

import typing

import pytest

from registermap.core.elements.field import Field
from registermap.core.elements.register import RegisterInstance
from registermap.core.io_model import FieldData
from registermap.core.memory import MemoryConfiguration
from registermap.core.set import SetCollection


class TestFieldGlobalIsDerivedFromLiveParentLinkage:
    """``field["global"]`` is a derived view of the field's parent-register
    linkage, never independently stored. ``GlobalParameter``
    (``registermap/core/elements/field/_parameters.py``) has no setter for
    an independent value and its ``.value`` recomputes on every read as
    ``Field.parent is None``.

    Regression guard, expected to pass -- not a RED test.
    specs/system/004-io-model-migration/ slice B9.
    """

    @pytest.fixture()
    def this_context(self) -> None:
        self.set_collection = SetCollection()
        self.memory = MemoryConfiguration()
        self.register = RegisterInstance(
            self.memory, set_collection=self.set_collection
        )

    def test_global_tracks_live_parent_linkage_through_conversions(
        self, this_context: None
    ) -> None:
        # Deliberately a multi-step *tracking* assertion, not a one-shot
        # snapshot: the value must follow the live __parent_register linkage
        # as it is re-pointed at runtime. If GlobalParameter.__evaluate_global
        # were changed to cache/store instead of recompute, a later step here
        # would still report the value from an earlier step and fail.
        test_field: Field = self.register.add_field("f", [0, 4], (0, 4))
        assert test_field["global"] is False

        test_field.convert_to_global()
        assert test_field["global"] is True

        test_field.convert_to_local(self.register)
        assert test_field["global"] is False

        test_field.convert_to_global()
        assert test_field["global"] is True

    def test_global_field_flips_to_false_on_convert_to_local(
        self, this_context: None
    ) -> None:
        test_field: Field = self.register.add_field(
            "g", [0, 4], (0, 4), is_global=True
        )
        assert test_field["global"] is True

        test_field.convert_to_local(self.register)

        assert test_field["global"] is False


class TestFieldDataHasNoGlobalField:
    """``FieldData`` has no ``global`` field and must not get one --
    ``global`` stays a derived view (same decision as ``Register.is_global``,
    slice RN3), so it is never a declared field and never an emitted core
    serialized key.

    Note: ``FieldData`` sets ``model_config = ConfigDict(extra="allow")``,
    so ``FieldData(**{"global": True})`` does not raise (``global`` is a
    Python keyword, so the literal ``FieldData(global=True)`` spelling is a
    ``SyntaxError``) -- the key is kept in ``__pydantic_extra__`` and would
    round-trip via ``model_dump()``; it is not "ignored". The robust guard
    is therefore the declared-field check below
    (``"global" not in FieldData.model_fields``) plus checking the real
    ``Field.data`` production path never emits it, NOT a ``pytest.raises``
    check.

    Regression guard, expected to pass -- not a RED test.
    specs/system/004-io-model-migration/ slice B9.
    """

    def test_global_is_not_a_declared_field(self) -> None:
        assert "global" not in FieldData.model_fields

    def test_global_is_not_an_emitted_key_for_a_normal_local_field(
        self,
    ) -> None:
        set_collection = SetCollection()
        memory = MemoryConfiguration()
        register = RegisterInstance(memory, set_collection=set_collection)
        local_field: Field = register.add_field("f", [0, 4], (0, 4))

        field_data: FieldData = local_field.data
        dumped: typing.Dict[str, typing.Any] = field_data.model_dump()
        dumped_by_alias: typing.Dict[str, typing.Any] = field_data.model_dump(
            by_alias=True
        )

        assert "global" not in dumped
        assert "global" not in dumped_by_alias

    def test_global_is_not_an_emitted_key_for_a_directly_built_field_data(
        self,
    ) -> None:
        field_data = FieldData(name="f", reset_value=0, size=4)

        assert "global" not in field_data.model_dump()
        assert "global" not in field_data.model_dump(by_alias=True)
