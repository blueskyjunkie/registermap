/*
 *
 * Module: {{ module.name }}
 *
 {%- if licenseText is not none %}
 {%- for line in licenseText %}
 * {{ line }}
 {%- endfor %}
 {%- endif %}
 *
 */

#ifndef {{ registerMapName|upper }}_{{ module.name|upper }}_H
#define {{ registerMapName|upper }}_{{ module.name|upper }}_H

#include <stdint.h>

#include "{{ registerMapName }}/macro/extern.h"
#include "{{ registerMapName }}/registerMap.h"
#include "{{ registerMapName }}/memory/memory.h"


{{ registerMapName|upper }}_OPEN_EXTERN_C
{%- for thisRegister in module.registers %}

struct {{ thisRegister.name }}_t
{
{%- for bitField in thisRegister.fields %}
  {{ bitField.type }} {{ bitField.name }}:{{ bitField.size }};
{%- endfor %}
};
{% endfor %}
{%- if  module.registers|count != 0 %}

struct {{ module.name }}_t
{
{%- for thisRegister in module.registers %}
{%- set pointerType = thisRegister.name~'_t* const' %}
  struct {{ pointerType }} {{ thisRegister.name }};
{% endfor -%}
};
{% endif %}
{{ registerMapName|upper }}_CLOSE_EXTERN_C

#endif
