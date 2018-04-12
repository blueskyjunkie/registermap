/*
 *
 {% for line in licenseText %}
 * {{ line }}
 {% endfor %}
 *
 */

#ifndef {{ registerMapName|upper }}_MACRO_H
#define {{ registerMapName|upper }}_MACRO_H

#ifdef __cplusplus

#define {{ registerMapName|upper }}_OPEN_EXTERN_C extern "C" {
#define {{ registerMapName|upper }}_CLOSE_EXTERN_C }

#else

/* Empty macro to disable extern C */
#define {{ registerMapName|upper }}_OPEN_EXTERN_C
#define {{ registerMapName|upper }}_CLOSE_EXTERN_C

#endif

#endif
