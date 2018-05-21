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

#ifndef {{ registerMapName|upper }}_{{ module.name|upper }}_HPP
#define {{ registerMapName|upper }}_{{ module.name|upper }}_HPP

#include <cstdint>

#include "{{ registerMapName }}/memory/memory.hpp"


namespace {{ registerMapName }}
{

  namespace {{ module.name }}
  {
    {%- for thisRegister in module.registers %}

    class {{ thisRegister.name }}_t
    {
      public:
      {%- for bitField in thisRegister.fields %}
        {{ bitField.type }} volatile {{ bitField.name }}:{{ bitField.size }};
      {%- endfor %}
    };

    {%- endfor %}

  }
{% if  module.registers|count != 0 %}

  class {{ module.name }}_t
  {
    public:
      {{ module.name }}_t( MemorySpace& thisMemory ) :
{%- for thisRegister in module.registers %}
{%- set pointerType = thisRegister.name~'_t volatile* const' %}
        {{ thisRegister.name }}( reinterpret_cast<{{ module.name }}::{{ pointerType }}>( thisMemory.base + {{ thisRegister.hexOffset }} ) ){{ "," if not loop.last }}
{%- endfor %}
      {};
{% for thisRegister in module.registers %}
{%- set pointerType = thisRegister.name~'_t volatile* const' %}
      {{ module.name }}::{{ pointerType }} {{ thisRegister.name }};
{%- endfor %}
  };

{% endif -%}

}

#endif
