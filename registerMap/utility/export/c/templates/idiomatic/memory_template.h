/*
 *
 * {{ registerMap.name }}
 *
 {%- for line in licenseText %}
 * {{ line }}
 {%- endfor %}
 *
 */

#ifndef {{ registerMap.name|upper }}_MEMORY_H
#define {{ registerMap.name|upper }}_MEMORY_H

#include <stdint.h>

#include "{{ registerMap.name }}/externMacro.h"


{{ registerMap.name|upper }}_OPEN_EXTERN_C

{% set memoryPointerType = memory.sizeType~'* const' -%}
struct MemorySpace_t
{
#ifdef OFF_TARGET_MEMORY

  uint_least32_t const allocated_memory_span;

  {{ memory.sizeType }} base[ {{ memory.size }} ];

#else

  {{ memoryPointerType }} base;

#endif
};

{{ registerMap.name|upper }}_CLOSE_EXTERN_C

#endif
