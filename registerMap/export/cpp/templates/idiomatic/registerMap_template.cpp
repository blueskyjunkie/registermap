/*
 *
 * {{ registerMap.name }}
 *
 {%- for line in licenseText %}
 * {{ line }}
 {%- endfor %}
 *
 */

#include "{{ registerMap.name }}/registerMap.hpp"


namespace {{ registerMap.name }}
{

  {{ registerMap.name }}_t {{ registerMap.name }};

}
