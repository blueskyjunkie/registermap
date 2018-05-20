#
# Copyright 2018 Russell Smiley
#
# This file is part of registerMap.
#
# registerMap is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# registerMap is distributed in the hope that it will be useful
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with registerMap.  If not, see <http://www.gnu.org/licenses/>.
#

import io
import jinja2
import os
import unittest

from registerMap import RegisterMap

from ..memory import Memory
from ..module import outputModule


thisPackage = 'registerMap.export.cpp'
templateDir = os.path.join( 'templates', 'idiomatic' )


class TestRegisterOutput( unittest.TestCase ) :
    def setUp( self ) :
        self.environment = jinja2.Environment(
            loader = jinja2.PackageLoader( thisPackage, templateDir ) )
        self.registerMap = RegisterMap()

        self.registerMap.memory.baseAddress = 0x20f0

        m1 = self.registerMap.addModule( 'm1' )

        r1 = m1.addRegister( 'r1' )

        r1.addField( 'f1', (0, 2) )
        r1.addField( 'f2', (3, 4) )
        r1.addField( 'f3', (5, 15) )

        self.moduleUnderTest = m1

        self.memory = Memory( self.registerMap.memory, self.registerMap.spanMemoryUnits )


    def testGoodRegisterData( self ) :
        expectedText = \
            """/*
 *
 * Module: m1
 *
 *
 */

#ifndef REGISTERMAP_M1_HPP
#define REGISTERMAP_M1_HPP

#include <cstdint>

#include "registerMap/memory/memory.hpp"


namespace registerMap
{

  namespace m1
  {

    class r1_t
    {
      public:
        std::uint_least8_t volatile f1:3;
        std::uint_least8_t volatile f2:2;
        std::uint_least16_t volatile f3:11;
    };

  }


  class m1_t
  {
    public:
      m1_t( MemorySpace& thisMemory ) :
        r1( reinterpret_cast<m1::r1_t volatile* const>( thisMemory.base + 0x0 ) )
      {};

      m1::r1_t volatile* const r1;
  };

}

#endif"""

        with io.StringIO() as registerFile :
            outputModule( self.moduleUnderTest, self.memory, registerFile, self.environment )

            registerFile.seek( 0 )
            actualText = registerFile.getvalue()

            self.assertEqual( expectedText, actualText )


class TestNoncontiguousRegisterOutput( unittest.TestCase ) :

    def setUp( self ) :
        self.environment = jinja2.Environment(
            loader = jinja2.PackageLoader( thisPackage, templateDir ) )
        self.registerMap = RegisterMap()

        self.registerMap.memory.baseAddress = 0x20f0

        self.m1 = self.registerMap.addModule( 'm1' )

        self.memory = Memory( self.registerMap.memory, self.registerMap.spanMemoryUnits )


    def testNoncontiguousFieldsSingleByteRegisterData( self ) :
        r1 = self.m1.addRegister( 'r1' )

        r1.addField( 'f1', (0, 1) )
        r1.addField( 'f2', (4, 5) )
        r1.addField( 'f3', (7, 7) )

        expectedText = \
            """/*
 *
 * Module: m1
 *
 *
 */

#ifndef REGISTERMAP_M1_HPP
#define REGISTERMAP_M1_HPP

#include <cstdint>

#include "registerMap/memory/memory.hpp"


namespace registerMap
{

  namespace m1
  {

    class r1_t
    {
      public:
        std::uint_least8_t volatile f1:2;
        std::uint_least8_t volatile :2;
        std::uint_least8_t volatile f2:2;
        std::uint_least8_t volatile :1;
        std::uint_least8_t volatile f3:1;
    };

  }


  class m1_t
  {
    public:
      m1_t( MemorySpace& thisMemory ) :
        r1( reinterpret_cast<m1::r1_t volatile* const>( thisMemory.base + 0x0 ) )
      {};

      m1::r1_t volatile* const r1;
  };

}

#endif"""
        self.__doTest( expectedText )


    def __doTest( self, expectedText ) :
        with io.StringIO() as registerFile :
            outputModule( self.m1, self.memory, registerFile, self.environment )

            registerFile.seek( 0 )
            actualText = registerFile.getvalue()

            self.assertEqual( expectedText, actualText )


    def testNoncontiguousFieldsStartsRegisterData( self ) :
        r1 = self.m1.addRegister( 'r1' )

        r1.addField( 'f1', (2, 4) )
        r1.addField( 'f2', (5, 5) )
        r1.addField( 'f3', (7, 7) )

        expectedText = \
            """/*
 *
 * Module: m1
 *
 *
 */

#ifndef REGISTERMAP_M1_HPP
#define REGISTERMAP_M1_HPP

#include <cstdint>

#include "registerMap/memory/memory.hpp"


namespace registerMap
{

  namespace m1
  {

    class r1_t
    {
      public:
        std::uint_least8_t volatile :2;
        std::uint_least8_t volatile f1:3;
        std::uint_least8_t volatile f2:1;
        std::uint_least8_t volatile :1;
        std::uint_least8_t volatile f3:1;
    };

  }


  class m1_t
  {
    public:
      m1_t( MemorySpace& thisMemory ) :
        r1( reinterpret_cast<m1::r1_t volatile* const>( thisMemory.base + 0x0 ) )
      {};

      m1::r1_t volatile* const r1;
  };

}

#endif"""
        self.__doTest( expectedText )


    def testNoncontiguousFieldsMultiByteRegisterData( self ) :
        r1 = self.m1.addRegister( 'r1' )

        r1.addField( 'f1', (0, 1) )
        r1.addField( 'f2', (4, 5) )
        r1.addField( 'f3', (7, 9) )

        expectedText = \
            """/*
 *
 * Module: m1
 *
 *
 */

#ifndef REGISTERMAP_M1_HPP
#define REGISTERMAP_M1_HPP

#include <cstdint>

#include "registerMap/memory/memory.hpp"


namespace registerMap
{

  namespace m1
  {

    class r1_t
    {
      public:
        std::uint_least8_t volatile f1:2;
        std::uint_least8_t volatile :2;
        std::uint_least8_t volatile f2:2;
        std::uint_least8_t volatile :1;
        std::uint_least8_t volatile f3:3;
        std::uint_least8_t volatile :6;
    };

  }


  class m1_t
  {
    public:
      m1_t( MemorySpace& thisMemory ) :
        r1( reinterpret_cast<m1::r1_t volatile* const>( thisMemory.base + 0x0 ) )
      {};

      m1::r1_t volatile* const r1;
  };

}

#endif"""
        self.__doTest( expectedText )


class TestEmptyModuleOutput( unittest.TestCase ) :
    def setUp( self ) :
        self.environment = jinja2.Environment(
            loader = jinja2.PackageLoader( thisPackage, templateDir ) )
        self.registerMap = RegisterMap()

        self.registerMap.memory.baseAddress = 0x20f0

        m1 = self.registerMap.addModule( 'm1' )

        self.moduleUnderTest = m1

        self.memory = Memory( self.registerMap.memory, self.registerMap.spanMemoryUnits )


    def testNoRegistersEmptyFile( self ) :
        expectedText = \
            """/*
 *
 * Module: m1
 *
 *
 */

#ifndef REGISTERMAP_M1_HPP
#define REGISTERMAP_M1_HPP

#include <cstdint>

#include "registerMap/memory/memory.hpp"


namespace registerMap
{

  namespace m1
  {

  }
}

#endif"""

        with io.StringIO() as registerFile :
            outputModule( self.moduleUnderTest, self.memory, registerFile, self.environment )

            registerFile.seek( 0 )
            actualText = registerFile.getvalue()

            self.assertEqual( expectedText, actualText )


    def testLicenseLines( self ) :
        expectedText = \
            """/*
 *
 * Module: m1
 *
 * This is a license text.
 * There could be some copyright applied.
 * Or any other distribution limitations.
 *
 */

#ifndef REGISTERMAP_M1_HPP
#define REGISTERMAP_M1_HPP

#include <cstdint>

#include "registerMap/memory/memory.hpp"


namespace registerMap
{

  namespace m1
  {

  }
}

#endif"""

        inputLicense = [
            'This is a license text.',
            'There could be some copyright applied.',
            'Or any other distribution limitations.',
        ]

        with io.StringIO() as registerFile :
            outputModule( self.moduleUnderTest, self.memory, registerFile, self.environment,
                          licenseText = inputLicense )

            registerFile.seek( 0 )
            actualText = registerFile.getvalue()

            self.assertEqual( expectedText, actualText )


if __name__ == '__main__' :
    unittest.main()
