/*
 *
 * Copyright 2018 Russell Smiley
 * SPDX-License-Identifier: MIT
 *
 */

#include <cstdint>

#include "catch.hpp"
#include "some/path/myRegisterMap/registermap.h"


SCENARIO( "memory values", "[memory]" )
{
  std::uint_least8_t const expectedValue = 10;

  GIVEN( "A memory space instantiated in the global register map" )
  {
    REQUIRE( expectedValue != myRegisterMap_memory.base[0] );

    WHEN( "the memory off target memory is modified" )
    {
      myRegisterMap_memory.base[0] = expectedValue;

      THEN( "the module memory reference reflects the base change" )
      {
        REQUIRE( expectedValue == myRegisterMap_memory.base[0] );
      }
    }
  }
}