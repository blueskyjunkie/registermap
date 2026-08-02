#  Copyright (c) 2023 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.

import pydantic
import pytest

from registermap.core.io_model._names import StructuredName
from registermap.core.io_model.field import FieldCollection, FieldData


class TestFieldData:
    def test_default(self):
        under_test = FieldData(
            name="f0",
            parent="m0.r0",
            reset_value=0,
            size=8,
        )

        assert under_test.description == ""
        assert under_test.summary == ""

    def test_values(self):
        under_test = FieldData(
            description="a field",
            summary="short summary",
            name="f0",
            parent="m0.r0",
            reset_value=3,
            size=8,
        )

        assert under_test.description == "a field"
        assert under_test.summary == "short summary"
        assert under_test.name == "f0"
        assert isinstance(under_test.parent, StructuredName)
        assert str(under_test.parent) == "m0.r0"
        assert under_test.reset_value == 3
        assert under_test.size == 8

    def test_from_dict(self):
        this_input = {
            "name": "f0",
            "parent": "m0.r0",
            "reset_value": 3,
            "size": 8,
        }

        under_test = FieldData.model_validate(this_input)

        assert under_test.name == "f0"
        assert str(under_test.parent) == "m0.r0"
        assert under_test.reset_value == 3
        assert under_test.size == 8

    def test_parent_rejects_field_level_name(self):
        with pytest.raises(pydantic.ValidationError):
            FieldData(
                name="f0",
                parent="m0.r0.f1",
                reset_value=0,
                size=8,
            )

    def test_parent_rejects_none(self):
        with pytest.raises(pydantic.ValidationError):
            FieldData(
                name="f0",
                parent=None,
                reset_value=0,
                size=8,
            )


class TestFieldEncapsulation:
    def test_from_dict(self):
        this_input = {
            "field": {
                "name": "f0",
                "parent": "m0.r0",
                "reset_value": 3,
                "size": 8,
            }
        }

        ta = pydantic.TypeAdapter(FieldCollection)
        result = ta.validate_python([this_input])

        assert len(result) == 1
        assert result[0].field.name == "f0"
