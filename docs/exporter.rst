Exporting to other formats
==========================

When the Python wheel is installed a command line utility becomes available to facilitate converting a register map YAML
file to other formats.

.. code-block:: bash

   export-map <register map YAML file> --registermap-name <my register map name> <export language> <export location>

The supported export languages are C, C++, Rust, and SVD (CMSIS-SVD XML). The optional register map name may be used to control the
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
| output (mandatory)          | The directory to output generated headers and source files. The directory must already |
|                             | exist. Subdirectories beneath it are created if not present. By default the following  |
|                             | directory/file tree is created (in C these are `.h` and `.c` files instead of `.hpp`   |
|                             | and `.cpp` files):                                                                     |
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
| output (mandatory)          | The directory to place the generated `.rs` files. Must already exist. By default the   |
|                             | following file tree is created:                                                        |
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

SVD export
----------

SVD export writes a single CMSIS-SVD XML description of the register map. It is intended for tools that consume SVD
files, such as debuggers and peripheral viewers.

.. code-block:: bash

   export-map <register map YAML file> --registermap-name <my register map name> svd <output directory>

The output directory must already exist. The file written is ``<my register map name>.svd`` (``registermap.svd`` when no
name is given) placed directly in that directory.

SVD export has no options beyond ``output``. The target schema is CMSIS-SVD 1.3.9. The top-level ``--license-file`` option is accepted but ignored for
``svd``, because the SVD output does not include license text. A warning is logged when it is given.

Each module instance becomes one SVD ``peripheral``. A module with a single instance is emitted under its own name at its
base address. A module with multiple instances is emitted once per instance, named ``<module name><instance index>``
(for example ``UART0``, ``UART1``), each at its own base address. The per-instance base addresses come from the
read-only ``Module.instance_base_addresses`` property, which lists one address per instance in ascending instance-index
order. An entry is ``None`` while that instance's address is unresolved, and SVD export refuses to write the file in
that case.

Limitations:

* Addresses are byte-valued, so the register map's ``memory_unit_bits`` must be a positive multiple of 8. Any other value
  raises ``ConfigurationError``. This applies to every byte-based target (C, C++, Rust and SVD), not only SVD; YAML
  export is unaffected.
* The ``<device>`` element has an empty ``<version>`` and a fixed ``<width>`` of 32. Its ``name``, ``description`` and
  ``addressUnitBits`` are not emitted, and strict tooling may reject the file.
* ``w1c`` and ``w0c`` field modes are emitted as write-only, which loses their clear-on-write meaning.
* Names and descriptions containing XML-illegal control characters or a carriage return raise ``ConfigurationError``.
* A derived peripheral name that collides with another module's name (module ``a`` with two instances plus a module
  ``a0``) raises ``ConfigurationError``.
* A register with no fields emits no ``<fields>`` element.
