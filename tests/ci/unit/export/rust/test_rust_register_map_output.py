#
# Copyright 2018 Russell Smiley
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

import pytest

from registermap import RegisterMap
from registermap.export.rust.options import RustOptions
from registermap.export.rust.register_map import Output


class TestRustRegisterMapOutputGenerateNoPrefix:
    @pytest.fixture()
    def elements_context(self):
        self.registermap = RegisterMap()
        self.registermap.memory.base_address = 0x2000
        core_module = self.registermap.add_module("m1")
        r1 = core_module.add_register("ctrl")
        r1.add_field("enable", (0, 0))
        r1.add_field("mode", (1, 2))
        r2 = core_module.add_register("flag")
        r2.add_field("ready", (0, 0))

    def test_generate_writes_flat_file_tree_with_expected_content(
        self, elements_context, tmp_path
    ):
        options = RustOptions()
        options.output = str(tmp_path)
        options.module_prefix = ""

        Output(options).generate(self.registermap, "mymap")

        lib_path = tmp_path / "lib.rs"
        memory_path = tmp_path / "memory.rs"
        peripherals_path = tmp_path / "peripherals.rs"
        module_path = tmp_path / "m1.rs"

        assert lib_path.is_file()
        assert memory_path.is_file()
        assert peripherals_path.is_file()
        assert module_path.is_file()

        lib_content = lib_path.read_text()
        assert "pub mod memory;" in lib_content
        assert "pub mod peripherals;" in lib_content
        assert "pub mod m1;" in lib_content

        memory_content = memory_path.read_text()
        assert "BASE_ADDRESS: usize = 0x2000;" in memory_content
        assert "MEMORY_SPAN_BYTES: usize = 2;" in memory_content

        module_content = module_path.read_text()
        assert "pub struct M1 {" in module_content
        assert "pub ctrl: Ctrl," in module_content
        assert "pub flag: Flag," in module_content

    def test_generate_raises_before_writing_any_file_on_identifier_collision(
        self, tmp_path
    ):
        registermap = RegisterMap()
        registermap.memory.base_address = 0x2000
        m1 = registermap.add_module("ctrl_reg")
        m1.add_register("status").add_field("ready", (0, 0))
        m2 = registermap.add_module("ctrl__reg")
        m2.add_register("status2").add_field("ready", (0, 0))

        options = RustOptions()
        options.output = str(tmp_path)
        options.module_prefix = ""

        with pytest.raises(RuntimeError) as exc_info:
            Output(options).generate(registermap, "mymap")

        # A bare RuntimeError from identifier validation, not the
        # NotImplementedError (itself a RuntimeError subclass) the current
        # generate() stub raises.
        assert type(exc_info.value) is RuntimeError

        assert list(tmp_path.iterdir()) == []


class TestRustRegisterMapOutputGenerateWithPrefix:
    @pytest.fixture()
    def elements_context(self):
        self.registermap = RegisterMap()
        self.registermap.memory.base_address = 0x2000
        core_module = self.registermap.add_module("m1")
        r1 = core_module.add_register("ctrl")
        r1.add_field("enable", (0, 0))
        r1.add_field("mode", (1, 2))
        r2 = core_module.add_register("flag")
        r2.add_field("ready", (0, 0))

    def test_generate_nests_module_files_under_module_prefix_subdirectory(
        self, elements_context, tmp_path
    ):
        options = RustOptions()
        options.output = str(tmp_path)
        options.module_prefix = "vendor"

        Output(options).generate(self.registermap, "mymap")

        lib_path = tmp_path / "lib.rs"
        prefix_directory = tmp_path / "vendor"
        memory_path = prefix_directory / "memory.rs"
        peripherals_path = prefix_directory / "peripherals.rs"
        module_path = prefix_directory / "m1.rs"

        # lib.rs stays at the output root, not under the prefix
        # subdirectory, since it's the file containing the wrapping
        # `pub mod vendor { ... }` block.
        assert lib_path.is_file()

        # memory.rs, peripherals.rs and <module>.rs must be nested under
        # <output>/vendor/ for the file-backed `mod x;` declarations
        # inside lib.rs's inline `pub mod vendor { ... }` block to
        # resolve per Rust's module system.
        assert memory_path.is_file()
        assert peripherals_path.is_file()
        assert module_path.is_file()

        lib_content = lib_path.read_text()
        assert "pub mod vendor {" in lib_content
        assert "    pub mod memory;" in lib_content
        assert "    pub mod peripherals;" in lib_content
        assert "    pub mod m1;" in lib_content

        # Nothing extra written flat at the output root: only lib.rs and
        # the vendor subdirectory itself. A stray flat memory.rs here
        # would mean the no-prefix code path leaked through.
        assert sorted(path.name for path in tmp_path.iterdir()) == [
            "lib.rs",
            "vendor",
        ]
