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

#ifndef {{ registermapName|upper }}_MEMORY_HPP
#define {{ registermapName|upper }}_MEMORY_HPP

#include <cstdint>


namespace {{ registermapName }}
{

{% set memoryPointerType = memory.size_type~' volatile* const' -%}
  class MemorySpace
  {
  public:

    static {{ memoryPointerType }}
      base;

#ifdef OFF_TARGET_MEMORY

    static constexpr std::uint_least32_t
      allocated_memory_span = {{ memory.size }};

    static {{ memory.size_type }} volatile
      off_target_memory[ allocated_memory_span ];

#endif

  };

}

#endif
