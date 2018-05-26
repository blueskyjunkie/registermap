/*
 *
 * {{ registerMap.name }}
 *
 {%- if licenseText is not none %}
 {%- for line in licenseText %}
 * {{ line }}
 {%- endfor %}
 {%- endif %}
 *
 */

#ifndef {{ registerMap.name|upper }}_H
#define {{ registerMap.name|upper }}_H

#include "{{ registerMap.name }}/macro/extern.h"
#include "{{ registerMap.name }}/memory/memory.h"

{% for thisModule in registerMap.modules -%}
#include "{{ registerMap.name }}/modules/{{ thisModule.name }}.h"
{% endfor %}

{{ registerMap.name|upper }}_OPEN_EXTERN_C
{%- set registerMapType = registerMap.name~'_t' %}
{%- if registerMap.modules|count != 0 %}

#pragma pack( {{ registerMap.memory.alignment }} )

struct {{ registerMapType }}
{
{%- for thisModule in registerMap.modules %}
{%- set pointerType = thisModule.name~'_t volatile* const' %}
  struct {{ pointerType }} {{ thisModule.name }};
{%- endfor %}
};

#pragma pack()


// Declare the register map instance for users.
extern struct MemorySpace_t {{ registerMap.name }}_memory;
extern struct {{ registerMap.name }}_t {{ registerMap.name }};
{%- endif %}

{{ registerMap.name|upper }}_CLOSE_EXTERN_C

#endif
