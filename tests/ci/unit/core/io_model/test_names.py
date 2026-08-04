#  Copyright (c) 2023 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.

import re

import pydantic
import pytest

from registermap.core.io_model._names import (
    FIELD_PATTERN,
    MODULE_GLOBAL_FIELD_PATTERN,
    REGISTER_PATTERN,
    STRUCTURED_NAME_PATTERN,
    StructuredName,
)


@pytest.fixture()
def structured_name_pattern():
    return re.compile(STRUCTURED_NAME_PATTERN)


class TestComponentPatterns:
    @pytest.mark.parametrize(
        ("pattern", "good_value"),
        [
            (MODULE_GLOBAL_FIELD_PATTERN, "m0"),
            (MODULE_GLOBAL_FIELD_PATTERN, "m110"),
            (REGISTER_PATTERN, "r0"),
            (REGISTER_PATTERN, "r42"),
            (FIELD_PATTERN, "f0"),
            (FIELD_PATTERN, "f7"),
        ],
    )
    def test_clean(self, pattern, good_value):
        if re.fullmatch(pattern, good_value) is None:
            pytest.fail(f"Expected good value failed, {good_value}")

    @pytest.mark.parametrize(
        ("pattern", "bad_value"),
        [
            (MODULE_GLOBAL_FIELD_PATTERN, "r0"),
            (MODULE_GLOBAL_FIELD_PATTERN, "m"),
            (MODULE_GLOBAL_FIELD_PATTERN, "M0"),
            (MODULE_GLOBAL_FIELD_PATTERN, "m0a"),
            (MODULE_GLOBAL_FIELD_PATTERN, "ma0"),
            (REGISTER_PATTERN, "m0"),
            (REGISTER_PATTERN, "r"),
            (FIELD_PATTERN, "b0"),
        ],
    )
    def test_bad(self, pattern, bad_value):
        if re.fullmatch(pattern, bad_value) is not None:
            pytest.fail(f"Expected bad value passed, {bad_value}")


class TestStructuredNamePattern:
    def test_local_field(self, structured_name_pattern):
        result = structured_name_pattern.match("m0.r0.f0")
        assert result.group("module_global_field") == "m0"
        assert result.group("register") == "r0"
        assert result.group("field") == "f0"

    def test_register(self, structured_name_pattern):
        result = structured_name_pattern.match("m0.r0")
        assert result.group("module_global_field") == "m0"
        assert result.group("register") == "r0"
        assert result.group("field") is None

    def test_module_global_field(self, structured_name_pattern):
        result = structured_name_pattern.match("m0")
        assert result.group("module_global_field") == "m0"
        assert result.group("register") is None
        assert result.group("field") is None


class TestStructuredName:
    def test_module_global_field(self):
        under_test = StructuredName("m0")

        assert under_test.module_global_field == "m0"
        assert under_test.register is None
        assert under_test.field is None

    def test_register(self):
        under_test = StructuredName("m0.r3")

        assert under_test.module_global_field == "m0"
        assert under_test.register == "r3"
        assert under_test.field is None

    def test_local_field(self):
        under_test = StructuredName("m0.r3.f1")

        assert under_test.module_global_field == "m0"
        assert under_test.register == "r3"
        assert under_test.field == "f1"

    def test_to_str(self):
        expected_value = "m0.r3.f1"
        under_test = StructuredName(expected_value)

        assert str(under_test) == expected_value

    def test_equal_when_same_value(self):
        assert StructuredName("m0.r3.f1") == StructuredName("m0.r3.f1")

    def test_not_equal_when_different_value(self):
        assert StructuredName("m0.r3.f1") != StructuredName("m0.r3.f2")

    def test_not_equal_to_other_type(self):
        assert StructuredName("m0") != "m0"

    def test_trailing_garbage_is_rejected(self):
        # Regression test: __init__ now uses re.fullmatch (not re.match), so
        # a value with a valid prefix but invalid trailing content is
        # rejected instead of silently accepted via a partial match.
        with pytest.raises(RuntimeError):
            StructuredName("m0.r0.f0garbage")

    def test_pydantic_parse(self):
        ta = pydantic.TypeAdapter(StructuredName)

        result = ta.validate_python("m3.r1.f4")

        assert isinstance(result, StructuredName)
        assert result.module_global_field == "m3"
        assert result.register == "r1"
        assert result.field == "f4"

    def test_pydantic_serialize(self):
        ta = pydantic.TypeAdapter(StructuredName)
        value = ta.validate_python("m3.r1.f4")

        result = ta.dump_python(value, mode="json")

        assert result == "m3.r1.f4"


class TestFromIndices:
    def test_module_global_field(self):
        under_test = StructuredName.from_indices(module_global_field=0)

        assert str(under_test) == "m0"

    def test_register(self):
        under_test = StructuredName.from_indices(
            module_global_field=0, register=3
        )

        assert str(under_test) == "m0.r3"

    def test_local_field(self):
        under_test = StructuredName.from_indices(
            module_global_field=0, register=3, field=1
        )

        assert str(under_test) == "m0.r3.f1"

    def test_field_without_register_is_rejected(self):
        with pytest.raises(RuntimeError):
            StructuredName.from_indices(module_global_field=0, field=1)


class TestNextModuleGlobalField:
    def test_bumps_from_zero(self):
        name, next_index = StructuredName.next_module_global_field(0)

        assert str(name) == "m0"
        assert next_index == 1

    def test_bumps_from_nonzero(self):
        name, next_index = StructuredName.next_module_global_field(5)

        assert str(name) == "m5"
        assert next_index == 6


class TestNextRegister:
    def test_bumps_from_zero(self):
        module = StructuredName("m2")

        name, next_index = StructuredName.next_register(module, 0)

        assert str(name) == "m2.r0"
        assert next_index == 1


class TestNextField:
    def test_bumps_from_zero(self):
        register = StructuredName("m2.r0")

        name, next_index = StructuredName.next_field(register, 0)

        assert str(name) == "m2.r0.f0"
        assert next_index == 1
