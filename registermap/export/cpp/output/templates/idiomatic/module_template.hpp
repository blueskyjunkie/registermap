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

#ifndef {{ registermapName|upper }}_{{ module.name|upper }}_HPP
#define {{ registermapName|upper }}_{{ module.name|upper }}_HPP

#include <cstdint>

#include "{{ prefixPath }}/memory/memory.hpp"

{% if  module.registers|count != 0 %}
namespace {{ registermapName }}
{

  namespace {{ module.name }}
  {
    {%- for thisRegister in module.registers %}

    class {{ thisRegister.name }}_t
    {
      public:
      {%- for bitField in thisRegister.fields %}
        {{ bitField.type }} {% if bitField.name %}volatile {{ bitField.name }}{% endif %}:{{ bitField.size }};
      {%- endfor %}
    };

    {%- endfor %}

  }


#pragma pack( {{ registermapMemoryAlignment }} )

  class {{ module.name }}_t
  {
    public:
{% for thisRegister in module.registers %}
{%- if thisRegister.preceding_gap_bytes != 0 %}
      uint8_t gap_{{ thisRegister.name }}[{{ thisRegister.preceding_gap_bytes }}];
{%- endif %}
      {{ module.name }}::{{ thisRegister.name }}_t volatile {{ thisRegister.name }};
{%- endfor %}
  };


#pragma pack()

}
{% else %}
// {{ registermapName }}::{{ module.name }} is an empty module
{%- endif %}

#endif
