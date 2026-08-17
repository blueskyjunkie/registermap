/*
 *
 * {{ registermapName }}
 *
 {%- if licenseText is not none %}
 {%- for line in licenseText %}
 * {{ line }}
 {%- endfor %}
 {%- endif %}
 *
 */

#include <cstdint>

#include "{{ prefixPath }}/memory/memory.hpp"


{% set memoryPointerType = memory.size_type~' volatile* const' -%}
namespace {{ registermapName }}
{

#ifndef OFF_TARGET_MEMORY

  {{ memoryPointerType }}
    MemorySpace::base = reinterpret_cast<{{ memoryPointerType }}>( {{ memory.base_address }} );

#else

  constexpr std::uint_least32_t
    MemorySpace::allocated_memory_span;

  {{ memory.size_type }} volatile
    MemorySpace::off_target_memory[];

  {{ memoryPointerType }}
    MemorySpace::base = MemorySpace::off_target_memory;

#endif

}
