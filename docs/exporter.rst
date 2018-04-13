Exporting to other formats
==========================

When the Python wheel is installed a command line utility becomes available to facilitate converting a register map YAML
file to other formats.

.. code-block:: bash

   export-map <register map YAML file> --registermap-name <my register map name> <export language> <export location>

For the moment only C and C++ export languages are available. The optional register map name may be used to control the
naming convention of files and folders, enabling the simultaneous installation of multiple register maps into a single
source tree location. The export location is a directory into which the register map source files will be installed. In
C and C++ these would be the necessary `include` and `source` folders, for example.
