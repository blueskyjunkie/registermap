# Copyright (c) 2018 Russell Smiley
#
# This file is part of registerMap.
#
# You should have received a copy of the GNU General Public License
# along with registerMap.  If not, see <http://www.gnu.org/licenses/>.

import io
import pathlib
import re

import pytest

from registermap.core._registermap import RegisterMap
from registermap.export.arguments import parse_arguments
from registermap.export.c.options import COptions
from registermap.export.c.register_map import Output as COutput
from registermap.export.cpp.options import CppOptions
from registermap.export.cpp.register_map import Output
from registermap.exporter import acquire_registermap, main


class ParseArgumentsSideEffect:
    def __init__(self, this_mocker):
        self.mocker = this_mocker
        self.mock_generator = None
        self.options = None

    def __call__(self, command_line_arguments):
        self.options = parse_arguments(command_line_arguments)

        self.mock_generator = self.mocker.create_autospec(Output)
        self.options.language_options.generator = self.mock_generator

        return self.options


class TestAcquireRegisterMap:
    def test_empty_register_map(self, mocker):
        mock_yaml_content = io.StringIO("")
        mocker.patch(
            "registermap.exporter.open", return_value=mock_yaml_content
        )
        actual_value = acquire_registermap("some/path")

        assert actual_value is None


class TestExporter:
    class ThisContext:
        def __init__(self, this_mocker):
            self.parser_side_effect = ParseArgumentsSideEffect(this_mocker)
            self.register_map = RegisterMap()

            m1 = self.register_map.add_module("m1")
            r1 = m1.add_register("r1")
            r1.add_field("f1", (0, 10))

            r2 = m1.add_register("r2")
            r2.add_field("f1", (0, 2))
            r2.add_field("f2", (5, 7))

    @pytest.fixture()
    def this_context(self, mocker):
        return TestExporter.ThisContext(mocker)

    def test_exporter_sequence(self, this_context, mocker):
        input_value = [
            "registerMap/path",
            "--license-file",
            "licenseFile/text",
            "c++",
            "output/path",
        ]
        expected_license_lines = [
            "a small\n",
            "license text\n",
        ]
        input_license_text = "".join(expected_license_lines)

        mocker.patch(
            "registermap.exporter.parse_arguments",
            side_effect=this_context.parser_side_effect,
        )
        mocker.patch(
            "registermap.exporter.open",
            return_value=io.StringIO(input_license_text),
        )
        mock_acquire_register_map = mocker.patch(
            "registermap.exporter.acquire_registermap",
            return_value=this_context.register_map,
        )
        main(input_value)

        mock_acquire_register_map.assert_called_once_with(
            this_context.parser_side_effect.options.registermap_file
        )

        # Check that the generator was instantiated correctly.
        this_context.parser_side_effect.mock_generator.assert_called_once_with(
            this_context.parser_side_effect.options.language_options,
            license_text_lines=expected_license_lines,
        )

        # Check that the generate method was called correctly.
        generator_instance = (
            this_context.parser_side_effect.mock_generator.return_value
        )
        generator_instance.generate.assert_called_once_with(
            this_context.register_map,
            this_context.parser_side_effect.options.registermap_name,
        )

    def test_license_file_none(self, this_context, mocker):
        input_value = ["registerMap/path", "c++", "output/path"]

        mocker.patch(
            "registermap.exporter.parse_arguments",
            side_effect=this_context.parser_side_effect,
        )
        mock_acquire_register_map = mocker.patch(
            "registermap.exporter.acquire_registermap",
            return_value=this_context.register_map,
        )
        main(input_value)

        mock_acquire_register_map.assert_called_once_with(
            this_context.parser_side_effect.options.registermap_file
        )

        mock_generator_instance = (
            this_context.parser_side_effect.mock_generator.return_value
        )
        mock_generator_instance.generate.assert_called_once_with(
            this_context.register_map,
            this_context.parser_side_effect.options.registermap_name,
        )

        # Check for the default register map name since no license file
        # specified.
        assert (
            "registermap"
            == this_context.parser_side_effect.options.registermap_name
        )


# A structured_name-shaped token: m<N>, optionally .r<N>, optionally .f<N>.
# Word-bounded so it doesn't false-positive inside a longer identifier that
# merely contains this substring.
_STRUCTURED_NAME_TOKEN_PATTERN = re.compile(r"\bm\d+(\.r\d+)?(\.f\d+)?\b")


class TestExportedSourceHasNoStructuredNameTokens:
    """Task 21 (design.md "Export impact"): the guardrail `005` task 14
    described but couldn't add yet, since at that point nothing in the
    export pipeline could reach a `structured_name` at all -- `export/base/
    *`'s view classes read `self._element["name"]`, the user-given name,
    never `structured_name` (confirmed unchanged by this spec too: `grep -rn
    "structured_name" registermap/export/` still returns zero hits). Now
    that `Module`/`Register`/`Field` each have a reachable `structured_name`
    (tasks 2-11), this test actually exercises something that could
    plausibly regress, rather than being untestable-by-construction.

    Deliberately avoids any module/register/field name shaped like the
    `structured_name` token pattern itself (e.g. `define_simple_register_map
    .py`'s `m1`/`m2`/`m3`, which triggered the unrelated task-16a bitmap-
    matching bug) -- those would make the regex match a real user-chosen
    name, a false positive unrelated to whether `structured_name` leaked
    into the output.
    """

    @pytest.fixture()
    def small_register_map(self):
        this_map = RegisterMap()

        module1 = this_map.add_module("firstModule")
        register1 = module1.add_register("firstRegister")
        register1.add_field("firstField", (0, 3))
        register1.add_field("firstGlobalField", (4, 5), is_global=True)

        module2 = this_map.add_module("secondModule")
        register2 = module2.add_register("secondRegister")
        register2.add_field("secondField", (0, 1))

        return this_map

    @staticmethod
    def _assert_no_structured_name_tokens(output_directory):
        generated_files = [
            path
            for path in pathlib.Path(output_directory).rglob("*")
            if path.is_file()
        ]
        assert len(generated_files) > 0

        for path in generated_files:
            generated_source = path.read_text()
            match = _STRUCTURED_NAME_TOKEN_PATTERN.search(generated_source)
            assert match is None, (
                "structured_name-shaped token {0!r} found in generated "
                "source {1}".format(match.group(0) if match else None, path)
            )

    def test_c_export_has_no_structured_name_tokens(
        self, small_register_map, tmp_path
    ):
        options = COptions()
        options.output = str(tmp_path)
        options.include_prefix = "some/prefix"
        options.pack_alignment = 1

        COutput(options).generate(small_register_map, "myRegisterMap")

        self._assert_no_structured_name_tokens(tmp_path)

    def test_cpp_export_has_no_structured_name_tokens(
        self, small_register_map, tmp_path
    ):
        options = CppOptions()
        options.output = str(tmp_path)
        options.include_prefix = "some/prefix"
        options.pack_alignment = 1

        Output(options).generate(small_register_map, "myRegisterMap")

        self._assert_no_structured_name_tokens(tmp_path)
