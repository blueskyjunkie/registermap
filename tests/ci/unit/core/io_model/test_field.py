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
from registermap.core.io_model.module import ModuleData


class TestFieldData:
    def test_default(self):
        under_test = FieldData(
            name="f0",
            structured_name="m0.r0.f0",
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
            structured_name="m0.r0.f0",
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
            "structured_name": "m0.r0.f0",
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
                structured_name="m0.r0.f0",
                parent="m0.r0.f1",
                reset_value=0,
                size=8,
            )

    def test_parent_none_is_valid_for_global_field(self):
        # A global field has no parent -- see
        # docs/getting-started-using-yaml.rst ("A global field must not
        # define a parent property") and FR-2. This used to be rejected
        # (test_parent_rejects_none); that was the wrong behavior for the
        # documented global-field case, not a deliberate restriction this
        # feature needed to preserve.
        under_test = FieldData(
            name="my-global-field",
            structured_name="m1",
            parent=None,
            reset_value=0,
            size=8,
        )

        assert under_test.parent is None


class TestFieldDataCreateGlobal:
    def test_first_global_field_gets_m0(self):
        field, next_index = FieldData.create_global(
            next_module_global_field_index=0,
            name="my-global-field",
            reset_value=0,
            size=8,
        )

        assert str(field.structured_name) == "m0"
        assert field.parent is None
        assert next_index == 1

    def test_shares_counter_with_modules(self):
        module1, next_index = ModuleData.create(
            next_module_global_field_index=0,
            name="module1",
            constraints={},
            instances=1,
            registers=[],
        )

        field, next_index = FieldData.create_global(
            next_module_global_field_index=next_index,
            name="my-global-field",
            reset_value=0,
            size=8,
        )

        module2, next_index = ModuleData.create(
            next_module_global_field_index=next_index,
            name="module2",
            constraints={},
            instances=1,
            registers=[],
        )

        assert str(module1.structured_name) == "m0"
        assert str(field.structured_name) == "m1"
        assert str(module2.structured_name) == "m2"


class TestFieldEncapsulation:
    def test_from_dict(self):
        this_input = {
            "field": {
                "name": "f0",
                "structured_name": "m0.r0.f0",
                "parent": "m0.r0",
                "reset_value": 3,
                "size": 8,
            }
        }

        ta = pydantic.TypeAdapter(FieldCollection)
        result = ta.validate_python([this_input])

        assert len(result) == 1
        assert result[0].field.name == "f0"
