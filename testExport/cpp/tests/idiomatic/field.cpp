/*
 *
 * Copyright 2018 Russell Smiley
 *
 * This file is part of registerMap.
 *
 * registerMap is free software: you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation, either version 3 of the License, or
 * (at your option) any later version.
 *
 * registerMap is distributed in the hope that it will be useful
 * but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
 * GNU General Public License for more details.
 *
 * You should have received a copy of the GNU General Public License
 * along with registerMap.  If not, see <http://www.gnu.org/licenses/>.
 *
 */

#include "catch.hpp"
#include "myRegisterMap/registerMap.hpp"


SCENARIO( "field values", "[field]" )
{

  GIVEN( "A field in a multi memory unit register" )
  {
    std::uint_least16_t* memoryValue =
      reinterpret_cast<std::uint_least16_t*>( myRegisterMap::myRegisterMap.memory.off_target_memory );
    *(memoryValue) = static_cast<std::uint_least16_t>( 0x18e5 );

    REQUIRE( 0xe5 == myRegisterMap::myRegisterMap.m1.r1->f1 );

    WHEN( "the field is written to " )
    {
      myRegisterMap::myRegisterMap.m1.r1->f1 = 0x2ac;

      THEN( "the register map contains the new values" )
      {
        REQUIRE( static_cast<std::uint_least16_t>( 0x1aac ) == *(memoryValue) );
      }
    }
  }
}


SCENARIO( "field values can be read from", "[field]" )
{

  GIVEN( "A field in a register with a non-zero value " )
  {
    std::uint_least16_t* memoryValue =
      reinterpret_cast<std::uint_least16_t*>( myRegisterMap::myRegisterMap.memory.off_target_memory );
    *(memoryValue) = static_cast<std::uint_least16_t>( 0x1aac );

    std::uint_least16_t const expectedValue = 0x2ac;

    REQUIRE( expectedValue == myRegisterMap::myRegisterMap.m1.r1->f1 );

    WHEN( "the field is read from" ) {
      std::uint_least16_t const actualValue = myRegisterMap::myRegisterMap.m1.r1->f1;

      THEN( "the read value is the expected value" )
      {
        REQUIRE( expectedValue == actualValue );
      }
    }
  }
}
