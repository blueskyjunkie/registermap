/*
 *
 * Copyright 2018 Russell Smiley
 * SPDX-License-Identifier: MIT
 *
 */

#include "catch.hpp"
#include "myRegisterMap/registermap.hpp"


SCENARIO( "memory values", "[memory]" )
{
  std::uint_least8_t const expectedValue = 10;

  GIVEN( "A memory space instantiated in the global register map" )
  {
    REQUIRE( expectedValue != myRegisterMap::myRegisterMap.memory.off_target_memory[0] );

    WHEN( "the memory off target memory is modified" )
    {
      myRegisterMap::myRegisterMap.memory.off_target_memory[0] = expectedValue;

      THEN( "the module memory reference reflects the base change" )
      {
        REQUIRE( expectedValue == myRegisterMap::myRegisterMap.memory.off_target_memory[0] );
      }
    }
  }
}