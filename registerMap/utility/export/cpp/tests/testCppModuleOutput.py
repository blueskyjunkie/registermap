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


thisPackage = 'registerMap.utility.export.cpp'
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

#ifndef __REGISTERMAP_M1_HPP
#define __REGISTERMAP_M1_HPP

#include <cstdint>

#include "registerMap/memory/memory.hpp"


namespace registerMap
{

  class r1_t
  {
    public:
      std::uint_least8_t f1:3;
      std::uint_least8_t f2:2;
      std::uint_least16_t f3:11;
  };


  class m1_t
  {
    public:
      m1_t( MemorySpace& thisMemory ) :
        r1( reinterpret_cast<r1_t* const>( thisMemory.base + 0x0 ) )
      {};

      r1_t* const r1;
  };

}

#endif"""

        with io.StringIO() as registerFile :
            outputModule( self.moduleUnderTest, self.memory, registerFile, self.environment )

            registerFile.seek( 0 )
            actualText = registerFile.getvalue()

            self.assertEqual( expectedText, actualText )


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

#ifndef __REGISTERMAP_M1_HPP
#define __REGISTERMAP_M1_HPP

#include <cstdint>

#include "registerMap/memory/memory.hpp"


namespace registerMap
{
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

#ifndef __REGISTERMAP_M1_HPP
#define __REGISTERMAP_M1_HPP

#include <cstdint>

#include "registerMap/memory/memory.hpp"


namespace registerMap
{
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
