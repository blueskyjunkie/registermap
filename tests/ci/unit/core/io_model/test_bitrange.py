#  Copyright (c) 2026 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.

import re

import pydantic
import pytest

from registermap.core.io_model import BitRangeData
from registermap.core.io_model._bitrange import BIT_RANGE_PATTERN


@pytest.fixture()
def bit_range_pattern():
    return re.compile(BIT_RANGE_PATTERN)


class TestBitRangeDataPattern:
    def test_clean(self, bit_range_pattern):
        result = bit_range_pattern.fullmatch("[2:4]")

        assert result.group("start") == "2"
        assert result.group("end") == "4"

    @pytest.mark.parametrize(
        "bad_value",
        [
            "2:4",
            "[2:4",
            "2:4]",
            "[2,4]",
            "[2:4:6]",
            "[-2:4]",
            "[2.0:4]",
        ],
    )
    def test_bad(self, bit_range_pattern, bad_value):
        if bit_range_pattern.fullmatch(bad_value) is not None:
            pytest.fail(f"Expected bad value passed, {bad_value}")


class TestBitRangeData:
    def test_parses_start_and_end(self):
        under_test = BitRangeData("[2:4]")

        assert under_test.start == 2
        assert under_test.end == 4

    def test_single_bit_range(self):
        under_test = BitRangeData("[3:3]")

        assert under_test.start == 3
        assert under_test.end == 3

    def test_to_str(self):
        expected_value = "[2:4]"
        under_test = BitRangeData(expected_value)

        assert str(under_test) == expected_value

    def test_equal_when_same_value(self):
        assert BitRangeData("[2:4]") == BitRangeData("[2:4]")

    def test_not_equal_when_different_value(self):
        assert BitRangeData("[2:4]") != BitRangeData("[2:5]")

    def test_not_equal_to_other_type(self):
        assert BitRangeData("[2:4]") != "[2:4]"

    def test_invalid_value_is_rejected(self):
        with pytest.raises(RuntimeError):
            BitRangeData("2:4")

    def test_pydantic_parse(self):
        ta = pydantic.TypeAdapter(BitRangeData)

        result = ta.validate_python("[2:4]")

        assert isinstance(result, BitRangeData)
        assert result.start == 2
        assert result.end == 4

    def test_pydantic_serialize(self):
        ta = pydantic.TypeAdapter(BitRangeData)
        value = ta.validate_python("[2:4]")

        result = ta.dump_python(value, mode="json")

        assert result == "[2:4]"

    def test_pydantic_rejects_invalid_value(self):
        ta = pydantic.TypeAdapter(BitRangeData)

        with pytest.raises(RuntimeError):
            ta.validate_python("2:4")


class TestFromIndices:
    def test_constructs_expected_range(self):
        under_test = BitRangeData.from_indices(2, 4)

        assert str(under_test) == "[2:4]"
        assert under_test.start == 2
        assert under_test.end == 4
