#  Copyright (c) 2017 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.

import logging

import pytest

from registermap.core._registermap import ParseError, RegisterMap

log = logging.getLogger(__name__)


class TestYamlLoadSave:
    def test_encode_decode(self):
        m = RegisterMap()

        m.memory.address_bits = 48
        m.memory.base_address = 0x1000
        m.memory.memory_unit_bits = 16
        m.memory.page_size_memory_units = 128
        m["description"] = "some description"
        m["summary"] = "a summary"
        self._create_sample_module(m, "m1")

        encoded_yaml_data = m.to_yaml_data()
        log.debug("Encoded yaml data: " + repr(encoded_yaml_data))
        decoded_map = RegisterMap.from_yaml_data(encoded_yaml_data)

        assert decoded_map.memory.address_bits == m.memory.address_bits
        assert decoded_map.memory.base_address == m.memory.base_address
        assert decoded_map.memory.memory_unit_bits == m.memory.memory_unit_bits
        assert (
            decoded_map.memory.page_size_memory_units
            == m.memory.page_size_memory_units
        )
        assert decoded_map["description"] == m["description"]
        assert decoded_map["summary"] == m["summary"]

        assert len(decoded_map["modules"]) == len(m["modules"])
        assert decoded_map["modules"]["m1"]["name"] == "m1"

    def _create_sample_module(self, this_map, module_name):
        sample_module = this_map.add_module(module_name)

        register_name = "r1"
        sample_module.addRegister(register_name)

        sample_module["registers"][register_name]["constraints"][
            "fixedAddress"
        ] = 0x1010
        sample_module["registers"][register_name]["description"] = (
            "some description"
        )
        sample_module["registers"][register_name]["mode"] = "ro"
        sample_module["registers"][register_name]["public"] = False
        sample_module["registers"][register_name]["summary"] = "a summary"

        sample_module["registers"][register_name].addField("f1", [3, 5], (3, 5))
        sample_module["registers"][register_name].addField("f2", [7, 7], (7, 7))

    def test_from_bad_yaml_data_raises(self):
        yaml_data = {"mode": "ro"}

        with pytest.raises(
            ParseError, match="^RegisterMap is not defined in yaml data"
        ):
            RegisterMap.from_yaml_data(yaml_data, optional=False)

    def test_optional_yaml_data(self):
        yaml_data = {"mode": "ro"}

        m = RegisterMap.from_yaml_data(yaml_data, optional=True)

        assert m.memory.address_bits is None
        assert m.memory.base_address == 0
        assert m.memory.memory_unit_bits == 8
        assert m.memory.page_size_memory_units is None
        assert len(m["modules"]) == 0

    def test_synchronization(self):
        this_map = RegisterMap()

        this_map.memory.address_bits = 48
        this_map.memory.base_address = 0
        this_map.memory.memory_unit_bits = 8
        this_map.memory.page_size_memory_units = None

        m1 = this_map.add_module("m1")
        r1 = m1.addRegister("r1")
        m2 = this_map.add_module("m2")
        r2 = m2.addRegister("r2")
        r2.addField("f2", [3, 10], (3, 10))
        r2["constraints"]["fixedAddress"] = 0x15

        encoded_yaml_data = this_map.to_yaml_data()
        log.debug("Encoded yaml data: " + repr(encoded_yaml_data))
        decoded_map = RegisterMap.from_yaml_data(encoded_yaml_data)

        # Changing the base address for each map must mean that elements end up
        # with the same addresses.
        this_map.memory.base_address = 0x10
        decoded_map.memory.base_address = 0x10

        # Existing registers and modules must reflect the base address change.
        assert decoded_map["modules"]["m1"].base_address == m1.base_address
        assert (
            decoded_map["modules"]["m1"]["registers"]["r1"].start_address
            == r1.start_address
        )
        assert decoded_map["modules"]["m2"].base_address == m2.base_address
        assert (
            decoded_map["modules"]["m2"]["registers"]["r2"].start_address
            == r2.start_address
        )
