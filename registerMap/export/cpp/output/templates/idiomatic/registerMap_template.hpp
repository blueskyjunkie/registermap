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

#ifndef {{ registerMap.name|upper }}_HPP
#define {{ registerMap.name|upper }}_HPP

{% for thisModule in registerMap.modules -%}
#include "{{ registerMap.name }}/modules/{{ thisModule.name }}.hpp"
{% endfor %}

{% set registerMapType = registerMap.name~'_t' -%}
namespace {{ registerMap.name }}
{
  {%- if registerMap.modules|count != 0 %}

  class {{ registerMapType }}
  {
    public:
      MemorySpace memory;

      {{ registerMapType }}() :
        {%- for thisModule in registerMap.modules %}
          {{ thisModule.name }}( memory ){{ "," if not loop.last }}
        {%- endfor %}
      {};
{% for thisModule in registerMap.modules %}
      {{ thisModule.name }}_t {{ thisModule.name }};
{%- endfor %}
  };


  // Declare the register map instance for users.
  extern {{ registerMap.name }}_t {{ registerMap.name }};
  {%- endif %}

}

#endif
