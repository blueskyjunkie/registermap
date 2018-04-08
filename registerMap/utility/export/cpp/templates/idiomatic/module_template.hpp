/*
 *
 * Module: {{ module.name }}
 *
 {%- for line in licenseText %}
 * {{ line }}
 {%- endfor %}
 *
 */

#ifndef __{{ registerMapName|upper }}_{{ module.name|upper }}_HPP
#define __{{ registerMapName|upper }}_{{ module.name|upper }}_HPP

#include <cstdint>

#include "{{ registerMapName }}/memory/memory.hpp"


namespace {{ registerMapName }}
{
  {%- for thisRegister in module.registers %}

  class {{ thisRegister.name }}_t
  {
    public:
    {%- for bitField in thisRegister.fields %}
      {{ bitField.type }} {{ bitField.name }}:{{ bitField.size }};
    {%- endfor %}
  };
  {%- endfor %}
{% if  module.registers|count != 0 %}

  class {{ module.name }}_t
  {
    public:
      {{ module.name }}_t( MemorySpace& thisMemory ) :
{%- for thisRegister in module.registers %}
{%- set pointerType = thisRegister.name~'_t* const' %}
        {{ thisRegister.name }}( reinterpret_cast<{{ pointerType }}>( thisMemory.base + {{ thisRegister.hexOffset }} ) ){{ "," if not loop.last }}
{%- endfor %}
      {};
{% for thisRegister in module.registers %}
{%- set pointerType = thisRegister.name~'_t* const' %}
      {{ pointerType }} {{ thisRegister.name }};
{%- endfor %}
  };

{% endif -%}

}

#endif
