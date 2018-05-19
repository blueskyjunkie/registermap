/*
 *
 * Module: {{ module.name }}
 *
 {%- for line in licenseText %}
 * {{ line }}
 {%- endfor %}
 *
 */

#include "{{ registerMap.name }}/modules/{{ module.name }}.hpp"

namespace {{ registerMap.name }}
{

  {{ module.name }}_t ;

}
