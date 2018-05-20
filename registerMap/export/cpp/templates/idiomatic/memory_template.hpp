/*
 *
 * {{ registerMap.name }}
 *
 {%- for line in licenseText %}
 * {{ line }}
 {%- endfor %}
 *
 */

#ifndef {{ registerMapName|upper }}_MEMORY_HPP
#define {{ registerMapName|upper }}_MEMORY_HPP

#include <cstdint>


namespace {{ registerMap.name }}
{

{% set memoryPointerType = memory.sizeType~' volatile* const' -%}
  class MemorySpace
  {
  public:

    static {{ memoryPointerType }}
      base;

#ifdef OFF_TARGET_MEMORY

    static constexpr std::uint_least32_t
      allocated_memory_span = {{ memory.size }};

    static {{ memory.sizeType }} volatile
      off_target_memory[ allocated_memory_span ];

#endif

  };

}

#endif
