#
# Copyright 2026 Russell Smiley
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

from registermap.core.elements.base import fold_user_defined
from registermap.core.io_model import FieldData, RegisterData


class TestFoldUserDefinedKnownKeys:
    def test_only_known_field_names_unchanged(self):
        field_data = {
            "name": "someField",
            "size": 4,
            "reset_value": 0,
        }

        actual = fold_user_defined(FieldData, dict(field_data))

        assert actual == field_data

    def test_only_known_aliases_unchanged(self):
        field_data = {
            "name": "someField",
            "size": 4,
            "resetValue": 0,
        }

        actual = fold_user_defined(FieldData, dict(field_data))

        assert actual == field_data

    def test_register_known_alias_unchanged(self):
        register_data = {
            "name": "someRegister",
            "bitFields": [],
        }

        actual = fold_user_defined(RegisterData, dict(register_data))

        assert actual == register_data


class TestFoldUserDefinedUnknownKeys:
    def test_unknown_top_level_key_folded_into_user_defined(self):
        register_data = {
            "name": "someRegister",
            "bitFields": [],
            "someLegacyParameter": 42,
        }

        actual = fold_user_defined(RegisterData, dict(register_data))

        assert "someLegacyParameter" not in actual
        assert actual["userDefined"] == {"someLegacyParameter": 42}
        assert actual["name"] == "someRegister"
        assert actual["bitFields"] == []

    def test_unknown_key_merges_with_existing_user_defined(self):
        field_data = {
            "name": "someField",
            "size": 4,
            "resetValue": 0,
            "userDefined": {"existingParameter": "keepMe"},
            "newLegacyParameter": "foldMe",
        }

        actual = fold_user_defined(FieldData, dict(field_data))

        assert "newLegacyParameter" not in actual
        assert actual["userDefined"] == {
            "existingParameter": "keepMe",
            "newLegacyParameter": "foldMe",
        }


class TestFoldUserDefinedUnderscoreKeys:
    def test_underscore_prefixed_key_kept_at_top_level(self):
        register_data = {
            "name": "someRegister",
            "bitFields": [],
            "_address": 0x10,
        }

        actual = fold_user_defined(RegisterData, dict(register_data))

        assert actual["_address"] == 0x10
        assert "_address" not in actual.get("userDefined", {})
