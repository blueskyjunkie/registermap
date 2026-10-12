Exporting to other formats
==========================

When the Python wheel is installed a command line utility becomes available to facilitate converting a register map YAML
file to other formats.

.. code-block:: bash

   export-map <register map YAML file> --registermap-name <my register map name> <export language> <export location>

The supported export languages are C, C++, and Rust. The optional register map name may be used to control the
naming convention of files and folders, enabling the simultaneous installation of multiple register maps into a single
source tree location. The export location is a directory into which the register map source files will be installed. In
C and C++ these would be the necessary `include` and `source` folders, for example.

C/C++ export
------------

C/C++ export includes the concept of "off target" vs "on target". On target means being compiled into the target
architecture, while off target means being compiled into architecture other than the target - usually a generic PC system
running Linux or Windows specifically for the purpose of running unit tests.

When compiling off target, the assumption is that the register map memory space is a contiguous series of addresses from
some start address up to an end address. The end address is the last used address of the last module; this
corresponds to the register map "span".

Use the define `-D OFF_TARGET_MEMORY` to compile off target.

C/C++ export options
^^^^^^^^^^^^^^^^^^^^

For the most part the C and C++ export options are the same. It will be noted in the text where any differences exist.

+-----------------------------+----------------------------------------------------------------------------------------+
| Command line option         | Description                                                                            |
+=============================+========================================================================================+
| output (mandatory)          | The directory to output generated headers and source files. The directory is created   |
|                             | if not present, along with any necessary subdirectories.                               |
|                             | By default the following directory/file tree is created (in C these are `.h` and `.c`  |
|                             | files instead of `.hpp` and `.cpp` files):                                             |
|                             |                                                                                        |
|                             | ::                                                                                     |
|                             |                                                                                        |
|                             |    .                                                                                   |
|                             |    ├── include                                                                         |
|                             |    │   └── < register map name >                                                       |
|                             |    │       ├── macro                                                                   |
|                             |    │       ├── memory                                                                  |
|                             |    │       ├── modules                                                                 |
|                             |    │       └── registermap.hpp                                                         |
|                             |    └── source                                                                          |
|                             |        ├── memory.cpp                                                                  |
|                             |        └── < register map name >.cpp                                                   |
+-----------------------------+----------------------------------------------------------------------------------------+
| --pack <integer> (optional) | The memory alignment size specified using `#pragma pack`. The packing value is enabled |
|                             | only for the registermap.                                                              |
+-----------------------------+----------------------------------------------------------------------------------------+
| --include-prefix <value>    | A prefix path to be pre-pended to `#include` directives in the register map. The value |
|      (optional)             | is also used as a prefix in the structure of the register map file hierarchy.          |
|                             | The prefixed include tree looks like this:                                             |
|                             |                                                                                        |
|                             | ::                                                                                     |
|                             |                                                                                        |
|                             |    .                                                                                   |
|                             |    ├── include                                                                         |
|                             |    │   └── < prefix path >                                                             |
|                             |    │       └── < register map name >                                                   |
|                             |    │           ├── macro                                                               |
|                             |    │           ├── memory                                                              |
|                             |    │           ├── modules                                                             |
|                             |    │           └── registermap.hpp                                                     |
|                             |    └── source                                                                          |
|                             |        └── < register map name >                                                       |
+-----------------------------+----------------------------------------------------------------------------------------+

           ├── memory.cpp
           └── < register map name >.cpp

Rust export
-----------

Rust export generates a ``#![no_std]`` crate: a ``Peripherals`` struct exposing one field per
module, each field an idiomatic wrapper around explicit shift/mask register accessors over the
register map's memory space.

.. code-block:: bash

   export-map <register map YAML file> --registermap-name <my register map name> rust <output directory>

Rust export shares the "off target" vs "on target" distinction described above for C/C++, but
implements it as a Cargo feature, ``off-target``, rather than a preprocessor define:

* On target (the default, no feature enabled): ``Peripherals::take()`` returns the singleton
  ``Peripherals`` exactly once (guarded by an atomic flag), and each register wraps a raw pointer
  into the register map's real memory-mapped address space.
* Off target (``--features off-target``): ``Peripherals::new_off_target()`` constructs an
  unlimited number of instances, and each register is backed by a ``core::cell::Cell`` instead of
  a raw pointer, so the generated code can be exercised with ``cargo test`` on a host machine with
  no target memory space present.

Rust export options
^^^^^^^^^^^^^^^^^^^^

+-----------------------------+----------------------------------------------------------------------------------------+
| Command line option         | Description                                                                            |
+=============================+========================================================================================+
| output (mandatory)          | The directory to place the generated `.rs` files. Created if not present. By default   |
|                             | the following file tree is created:                                                    |
|                             |                                                                                        |
|                             | ::                                                                                     |
|                             |                                                                                        |
|                             |    .                                                                                   |
|                             |    ├── lib.rs                                                                          |
|                             |    ├── memory.rs                                                                       |
|                             |    ├── peripherals.rs                                                                  |
|                             |    └── < module >.rs                                                                   |
+-----------------------------+----------------------------------------------------------------------------------------+
| --module-prefix <value>     | A single Rust identifier to nest the generated module (memory, peripherals, and        |
|      (optional)             | per-module files) under, as a `pub mod <value> { ... }` block in `lib.rs` rather than  |
|                             | at the crate root (not a multi-segment path). When given, the generated `.rs` files    |
|                             | (other than `lib.rs`) are written into an `<output>/<value>` subdirectory:             |
|                             |                                                                                        |
|                             | ::                                                                                     |
|                             |                                                                                        |
|                             |    .                                                                                   |
|                             |    ├── lib.rs                                                                          |
|                             |    └── < module prefix >                                                               |
|                             |        ├── memory.rs                                                                   |
|                             |        ├── peripherals.rs                                                              |
|                             |        └── < module >.rs                                                               |
+-----------------------------+----------------------------------------------------------------------------------------+
