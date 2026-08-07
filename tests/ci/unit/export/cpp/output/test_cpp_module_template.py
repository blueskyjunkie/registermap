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

import jinja2
import pytest

import registermap.export.base.template
from registermap import RegisterMap as ImportedRegisterMap
from registermap.export.cpp.elements.memory import Memory
from registermap.export.cpp.elements.registerMap import RegisterMap
from registermap.export.cpp.output.module import ModuleTemplates
from tests.ci.unit.export.common_cpp_c.output import do_template_test

CREATE_DIRECTORY_MODULE_PATH = (
    "registermap.export.cpp.output.module.ModuleTemplates.createDirectory"
)
OPEN_MODULE_PATH = "registermap.export.commonCppC.output.module.open"


class TestModuleTemplates:
    @pytest.fixture()
    def elements_context(self):
        self.expectedName = "someName"
        self.includeDirectory = "include/path"
        self.sourceDirectory = "source/path"

        self.__setupRegisterMap()

        self.memory = Memory(
            self.register_map.memory, self.register_map.span_memory_units
        )

    def __setupRegisterMap(self):
        registermap = ImportedRegisterMap()

        registermap.memory.base_address = 0x20F0

        self.m1 = registermap.add_module("m1")

        r1 = self.m1.addRegister("r1")

        r1.addField("f1", (0, 2))
        r1.addField("f2", (3, 4))
        r1.addField("f3", (5, 15))

        self.register_map = RegisterMap(self.expectedName, registermap)

    def testInitialCreatedFiles(self, elements_context, mocker):
        paths = ModuleTemplates.Paths()
        paths.includeDirectory = self.includeDirectory
        paths.includePrefix = "this/prefix"
        paths.sourceDirectory = self.includeDirectory

        output_under_test = ModuleTemplates(paths, self.register_map)
        mock_template = mocker.create_autospec(jinja2.Template)
        mock_create_directory = mocker.patch(
            CREATE_DIRECTORY_MODULE_PATH, return_value=True
        )
        mocker.patch(OPEN_MODULE_PATH)
        mocker.patch.object(
            registermap.export.base.template.jinja2.Environment,
            "get_template",
            return_value=mock_template,
        )
        output_under_test.apply()

        expected_files = ["include/path/modules/m1.hpp"]

        assert expected_files == output_under_test.createdFiles

        mock_template.render.assert_called_once()

        mock_create_directory.assert_has_calls(
            [
                mocker.call(output_under_test.moduleDirectory),
            ]
        )

    def test_contiguous_fields_register_data(self, elements_context):
        expected_text = """/*
 *
 * Module: m1
 *
 *
 */

#ifndef SOMENAME_M1_HPP
#define SOMENAME_M1_HPP

#include <cstdint>

#include "this/prefix/memory/memory.hpp"


namespace someName
{

  namespace m1
  {

    class r1_t
    {
      public:
        std::uint8_t volatile f1:3;
        std::uint8_t volatile f2:2;
        std::uint16_t volatile f3:11;
    };

  }


#pragma pack(  )

  class m1_t
  {
    public:

      m1::r1_t volatile r1;
  };


#pragma pack()

}


#endif
"""
        paths = ModuleTemplates.Paths()
        paths.includeDirectory = self.includeDirectory
        paths.includePrefix = "this/prefix"
        paths.sourceDirectory = self.includeDirectory

        output_under_test = ModuleTemplates(paths, self.register_map)
        actual_lines = do_template_test(
            output_under_test, OPEN_MODULE_PATH, CREATE_DIRECTORY_MODULE_PATH
        )

        actualText = "{}".format("".join(actual_lines))
        assert expected_text == actualText


class TestNoncontiguousRegisterOutput:
    @pytest.fixture()
    def elements_context(self):
        self.expectedName = "someName"
        self.includeDirectory = "include/path"
        self.sourceDirectory = "source/path"

        registermap = ImportedRegisterMap()
        registermap.memory.base_address = 0x20F0

        self.m1 = registermap.add_module("m1")

        self.register_map = RegisterMap(self.expectedName, registermap)
        self.memory = Memory(
            self.register_map.memory, self.register_map.span_memory_units
        )

    def test_noncontiguous_fields_single_byte_register_data(
        self, elements_context
    ):
        r1 = self.m1.addRegister("r1")

        r1.addField("f1", (0, 1))
        r1.addField("f2", (4, 5))
        r1.addField("f3", (7, 7))

        expectedText = """/*
 *
 * Module: m1
 *
 *
 */

#ifndef SOMENAME_M1_HPP
#define SOMENAME_M1_HPP

#include <cstdint>

#include "this/prefix/memory/memory.hpp"


namespace someName
{

  namespace m1
  {

    class r1_t
    {
      public:
        std::uint8_t volatile f1:2;
        std::uint8_t volatile :2;
        std::uint8_t volatile f2:2;
        std::uint8_t volatile :1;
        std::uint8_t volatile f3:1;
    };

  }


#pragma pack(  )

  class m1_t
  {
    public:

      m1::r1_t volatile r1;
  };


#pragma pack()

}


#endif
"""
        paths = ModuleTemplates.Paths()
        paths.includeDirectory = self.includeDirectory
        paths.includePrefix = "this/prefix"
        paths.sourceDirectory = self.includeDirectory

        output_under_test = ModuleTemplates(paths, self.register_map)
        actual_lines = do_template_test(
            output_under_test, OPEN_MODULE_PATH, CREATE_DIRECTORY_MODULE_PATH
        )

        assert expectedText.splitlines(keepends=True) == actual_lines

    def test_noncontiguous_fields_starts_register_data(self, elements_context):
        r1 = self.m1.addRegister("r1")

        r1.addField("f1", (2, 4))
        r1.addField("f2", (5, 5))
        r1.addField("f3", (7, 7))

        expected_text = """/*
 *
 * Module: m1
 *
 *
 */

#ifndef SOMENAME_M1_HPP
#define SOMENAME_M1_HPP

#include <cstdint>

#include "this/prefix/memory/memory.hpp"


namespace someName
{

  namespace m1
  {

    class r1_t
    {
      public:
        std::uint8_t volatile :2;
        std::uint8_t volatile f1:3;
        std::uint8_t volatile f2:1;
        std::uint8_t volatile :1;
        std::uint8_t volatile f3:1;
    };

  }


#pragma pack(  )

  class m1_t
  {
    public:

      m1::r1_t volatile r1;
  };


#pragma pack()

}


#endif
"""
        paths = ModuleTemplates.Paths()
        paths.includeDirectory = self.includeDirectory
        paths.includePrefix = "this/prefix"
        paths.sourceDirectory = self.includeDirectory

        output_under_test = ModuleTemplates(paths, self.register_map)
        actual_lines = do_template_test(
            output_under_test, OPEN_MODULE_PATH, CREATE_DIRECTORY_MODULE_PATH
        )

        assert expected_text.splitlines(keepends=True) == actual_lines

    def testNoncontiguousFieldsMultiByteRegisterData(self, elements_context):
        r1 = self.m1.addRegister("r1")

        r1.addField("f1", (0, 1))
        r1.addField("f2", (4, 5))
        r1.addField("f3", (7, 9))

        expectedText = """/*
 *
 * Module: m1
 *
 *
 */

#ifndef SOMENAME_M1_HPP
#define SOMENAME_M1_HPP

#include <cstdint>

#include "this/prefix/memory/memory.hpp"


namespace someName
{

  namespace m1
  {

    class r1_t
    {
      public:
        std::uint8_t volatile f1:2;
        std::uint8_t volatile :2;
        std::uint8_t volatile f2:2;
        std::uint8_t volatile :1;
        std::uint8_t volatile f3:3;
        std::uint8_t volatile :6;
    };

  }


#pragma pack(  )

  class m1_t
  {
    public:

      m1::r1_t volatile r1;
  };


#pragma pack()

}


#endif
"""
        paths = ModuleTemplates.Paths()
        paths.includeDirectory = self.includeDirectory
        paths.includePrefix = "this/prefix"
        paths.sourceDirectory = self.includeDirectory

        outputUnderTest = ModuleTemplates(paths, self.register_map)
        actualLines = do_template_test(
            outputUnderTest, OPEN_MODULE_PATH, CREATE_DIRECTORY_MODULE_PATH
        )

        actualText = "".join(actualLines)
        assert expectedText == actualText


class TestEmptyModuleOutput:
    @pytest.fixture()
    def elements_context(self):
        self.expected_name = "someName"
        self.include_directory = "include/path"
        self.source_directory = "source/path"

        registermap = ImportedRegisterMap()
        registermap.memory.base_address = 0x20F0

        m1 = registermap.add_module("m1")

        self.module_under_test = m1

        self.register_map = RegisterMap(self.expected_name, registermap)

    def test_no_registers_empty_file(self, elements_context):
        expected_text = """/*
 *
 * Module: m1
 *
 *
 */

#ifndef SOMENAME_M1_HPP
#define SOMENAME_M1_HPP

#include <cstdint>

#include "this/prefix/memory/memory.hpp"


// someName::m1 is an empty module

#endif
"""
        paths = ModuleTemplates.Paths()
        paths.includeDirectory = self.include_directory
        paths.includePrefix = "this/prefix"
        paths.sourceDirectory = self.include_directory

        output_under_test = ModuleTemplates(paths, self.register_map)
        actual_lines = do_template_test(
            output_under_test, OPEN_MODULE_PATH, CREATE_DIRECTORY_MODULE_PATH
        )

        actual_text = "".join(actual_lines)
        assert expected_text == actual_text

    def test_license_lines(self, elements_context):
        expected_text = """/*
 *
 * Module: m1
 *
 * This is a license text.
 * There could be some copyright applied.
 * Or any other distribution limitations.
 *
 */

#ifndef SOMENAME_M1_HPP
#define SOMENAME_M1_HPP

#include <cstdint>

#include "this/prefix/memory/memory.hpp"


// someName::m1 is an empty module

#endif
"""

        input_license = [
            "This is a license text.",
            "There could be some copyright applied.",
            "Or any other distribution limitations.",
        ]

        paths = ModuleTemplates.Paths()
        paths.includeDirectory = self.include_directory
        paths.includePrefix = "this/prefix"
        paths.sourceDirectory = self.include_directory

        output_under_test = ModuleTemplates(
            paths, self.register_map, licenseTextLines=input_license
        )
        actual_lines = do_template_test(
            output_under_test, OPEN_MODULE_PATH, CREATE_DIRECTORY_MODULE_PATH
        )

        actual_text = "".join(actual_lines)
        assert expected_text == actual_text
