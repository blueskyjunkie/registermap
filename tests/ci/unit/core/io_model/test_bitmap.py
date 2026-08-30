#  Copyright (c) 2023 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.

import pydantic

from registermap.core.io_model import BitRangeData, RegisterData, StructuredName
from registermap.core.io_model._bitmap import BitMapCollection, BitMapData


class TestBitMapData:
    def test_source(self):
        under_test = BitMapData(
            destination_id="m0.r0.f0",
            destination="[0:3]",
            source="[4:7]",
        )

        assert isinstance(under_test.destination_id, StructuredName)
        assert under_test.source == BitRangeData.from_indices(4, 7)

    def test_destination(self):
        under_test = BitMapData(
            destination_id="m0.r0.f0",
            destination="[0:3]",
            source="[4:7]",
        )

        assert under_test.destination == BitRangeData.from_indices(0, 3)

    def test_destination_id(self):
        under_test = BitMapData(
            destination_id="m0.r0.f0",
            destination="[0:3]",
            source="[4:7]",
        )

        assert str(under_test.destination_id) == "m0.r0.f0"

    def test_from_dict(self):
        this_input = {
            "destination_id": "m0.r0.f0",
            "destination": "[0:3]",
            "source": "[4:7]",
        }

        under_test = BitMapData.model_validate(this_input)

        assert str(under_test.destination_id) == "m0.r0.f0"
        assert under_test.destination == BitRangeData.from_indices(0, 3)
        assert under_test.source == BitRangeData.from_indices(4, 7)

    def test_from_dict_with_legacy_camel_case_key(self):
        this_input = {
            "destinationId": "m0.r0.f0",
            "destination": "[0:3]",
            "source": "[4:7]",
        }

        under_test = BitMapData.model_validate(this_input)

        assert str(under_test.destination_id) == "m0.r0.f0"

    def test_destination_id_falls_back_to_plain_string_when_not_structured(
        self,
    ):
        # RN10 (specs/system/004-io-model-migration/): a destination that
        # hasn't been assigned a structured_name yet is identified by its
        # legacy canonical_id instead, e.g. "module1.register1" -- a plain
        # string that doesn't match STRUCTURED_NAME_PATTERN. destination_id
        # must accept it rather than raising.
        under_test = BitMapData(
            destination_id="module1.register1",
            destination="[0:3]",
            source="[4:7]",
        )

        assert under_test.destination_id == "module1.register1"
        assert not isinstance(under_test.destination_id, StructuredName)


class TestBitMapDataLegacyOmitGuard:
    """Guards that a minimal real legacy bitmap entry still validates: all
    three BitMapData fields are required, but legacy BitMap.to_yaml_data()
    always emits every entry with all of them (no legacy-omit case).
    Regression guard, expected to pass -- not a RED test.
    specs/system/004-io-model-migration/ Slice B7.6 sub-task 2.3.
    """

    def test_minimal_legacy_bitmap_entry_validates(self):
        # Exactly the per-entry shape legacy BitMap.to_yaml_data() appends:
        # {"source": "[..]", "destination": "[..]", "destinationId": "..."}.
        legacy_entry = {
            "source": "[4:7]",
            "destination": "[0:3]",
            "destinationId": "m0.r0.f0",
        }

        under_test = BitMapData.model_validate(legacy_entry)

        assert str(under_test.destination_id) == "m0.r0.f0"
        assert under_test.destination == BitRangeData.from_indices(0, 3)
        assert under_test.source == BitRangeData.from_indices(4, 7)


class TestBitMapDataCreate:
    def test_target_is_taken_from_the_referenced_elements_structured_name(
        self,
    ):
        target = StructuredName("m0.r0.f0")

        under_test = BitMapData.create(
            target=target,
            destination="[0:3]",
            source="[4:7]",
        )

        assert under_test.destination_id == target
        assert under_test.destination == BitRangeData.from_indices(0, 3)
        assert under_test.source == BitRangeData.from_indices(4, 7)

    def test_target_accepts_a_plain_canonical_id_string(self):
        # RN10: falling back to a canonical_id (not a real StructuredName)
        # for a destination that hasn't been assigned one yet.
        under_test = BitMapData.create(
            target="module1.register1",
            destination="[0:3]",
            source="[4:7]",
        )

        assert under_test.destination_id == "module1.register1"


class TestBitMapCollection:
    def test_validates_list_of_bit_maps(self):
        this_input = [
            {
                "destination_id": "m0.r0.f0",
                "destination": "[0:3]",
                "source": "[4:7]",
            },
            {
                "destination_id": "m0.r0.f1",
                "destination": "[4:7]",
                "source": "[0:3]",
            },
        ]

        result = pydantic.TypeAdapter(BitMapCollection).validate_python(
            this_input
        )

        assert len(result) == 2
        assert all(isinstance(item, BitMapData) for item in result)
        assert str(result[0].destination_id) == "m0.r0.f0"
        assert str(result[1].destination_id) == "m0.r0.f1"


class TestRegisterDataBitMap:
    def test_register_accepts_bit_map_list(self):
        under_test = RegisterData(
            name="r0",
            structured_name="m0.r0",
            constraints={},
            bit_fields=[],
            bit_map=[
                {
                    "destination_id": "m0.r0.f0",
                    "destination": "[0:3]",
                    "source": "[4:7]",
                },
            ],
        )

        assert len(under_test.bit_map) == 1
        assert under_test.bit_map[0].destination == BitRangeData.from_indices(
            0, 3
        )
