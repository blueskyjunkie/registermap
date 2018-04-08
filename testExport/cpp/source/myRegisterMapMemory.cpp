/*
 *
 * myRegisterMap
 *
 *
 */

#include <cstdint>

#include "myRegisterMap/memory/memory.hpp"


namespace myRegisterMap
{

  constexpr std::uint_least32_t
    MemorySpace::allocated_memory_span;


#ifndef OFF_TARGET_MEMORY

  std::uint_least8_t* const
    MemorySpace::base = reinterpret_cast<std::uint_least8_t* const>( 0x2010 );

#else

  std::uint_least8_t
    MemorySpace::off_target_memory[];

  std::uint_least8_t* const
    MemorySpace::base = MemorySpace::off_target_memory;

#endif

}