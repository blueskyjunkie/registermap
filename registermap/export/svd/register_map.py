#
# Copyright 2018 Russell Smiley
#
# This file is part of registermap.
#
# registermap is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# registermap is distributed in the hope that it will be useful
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with registermap.  If not, see <http://www.gnu.org/licenses/>.
#

"""CMSIS-SVD register map output."""

import logging
import os
import re
import typing
import xml.etree.ElementTree as ET

from ...exceptions import ConfigurationError
from ..base import OutputBase
from .elements import Module as SvdModule
from .elements import Register as SvdRegister
from .elements import RegisterMap as SvdRegisterMap

log = logging.getLogger(__name__)


class _Instance(typing.NamedTuple):
    """One peripheral instance collected before emission."""

    address_bytes: int
    module_name: str
    instance_index: int
    instance_count: int
    module: SvdModule


# Register mode -> CMSIS-SVD <access>. w1c/w0c are write-to-clear, which SVD
# only expresses via modifiedWriteValues; write-only is a conservative
# approximation until that is supported. See the "Export impact"
# section of specs/features/completed/014-cmsis-svd-export/design.md.
_SVD_ACCESS_BY_MODE: typing.Dict[str, str] = {
    "ro": "read-only",
    "rw": "read-write",
    "wo": "write-only",
    # TODO: emit modifiedWriteValues (oneToClear / zeroToClear) for w1c/w0c.
    "w1c": "write-only",
    "w0c": "write-only",
}


# Anything outside XML 1.0 Char (minus \r, which ElementTree round-trips as
# \n). Such text is rejected rather than emitted unparseable or altered.
_XML_UNSAFE_CHAR = re.compile(
    "[^\t\n\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]"
)


def _text(kind: str, owner: str, value: str) -> str:
    """Return value, raising ConfigurationError if it is not XML-safe."""
    match = _XML_UNSAFE_CHAR.search(value)
    if match:
        raise ConfigurationError(
            "SVD {0} '{1}' text contains character {2!r} which cannot be "
            "represented in XML.".format(kind, owner, match.group())
        )
    return value


def _add_registers(peripheral: ET.Element, module: SvdModule) -> None:
    """Append a <registers> container holding each register of the module."""
    registers = ET.SubElement(peripheral, "registers")
    # Index loop: mypy rejects direct iteration (no __iter__ on indirection).
    ordered = sorted(
        (module.registers[index] for index in range(len(module.registers))),
        key=lambda register: register.address_offset_bytes,
    )
    for register in ordered:
        register_element = ET.SubElement(registers, "register")
        ET.SubElement(register_element, "name").text = _text(
            "register", register.name, register.name
        )
        if register.description:
            ET.SubElement(register_element, "description").text = _text(
                "register", register.name, register.description
            )
        ET.SubElement(register_element, "addressOffset").text = hex(
            register.address_offset_bytes
        )
        ET.SubElement(register_element, "size").text = str(register.size_bits)
        ET.SubElement(register_element, "access").text = _SVD_ACCESS_BY_MODE[
            register.mode
        ]
        _add_fields(register_element, register)


def _add_fields(register_element: ET.Element, register: SvdRegister) -> None:
    """Append a <fields> container, ordered by bit offset, if there are any."""
    # Index loop: mypy rejects direct iteration (no __iter__ on indirection).
    collected = [
        register.fields[index] for index in range(len(register.fields))
    ]
    if not collected:
        return
    fields = ET.SubElement(register_element, "fields")
    for field in sorted(collected, key=lambda field: field.bit_offset):
        field_element = ET.SubElement(fields, "field")
        ET.SubElement(field_element, "name").text = _text(
            "field", field.name, field.name
        )
        if field.description:
            ET.SubElement(field_element, "description").text = _text(
                "field", field.name, field.description
            )
        ET.SubElement(field_element, "bitOffset").text = str(field.bit_offset)
        ET.SubElement(field_element, "bitWidth").text = str(field.bit_width)


class Output(OutputBase):
    """
    Export a CMSIS-SVD representation of the register map.
    """

    def __init__(
        self,
        output_options: typing.Any,
        license_text_lines: typing.Optional[typing.List[str]] = None,
    ) -> None:
        super().__init__(
            output_options,
            [] if license_text_lines is None else license_text_lines,
        )
        if self.license_text_lines:
            log.warning(
                "License file is ignored for the svd target; SVD output has "
                "no license header."
            )

    def generate(
        self, registermap: typing.Any, registermap_name: str
    ) -> typing.Any:
        """
        Export the register map representation as a single SVD file.

        :param registermap: A RegisterMap instance for export.
        :param registermap_name: A public name for the register map, used as
        the output file stem.
        """
        svd_registermap = SvdRegisterMap(registermap_name, registermap)

        device = ET.Element("device")
        ET.SubElement(device, "version")
        ET.SubElement(device, "width").text = "32"
        device.append(
            ET.Comment("TODO: device-level hooks (version, width, ...)")
        )
        peripherals = ET.SubElement(device, "peripherals")

        # Collect every instance first (raises on unresolved addresses), then
        # sort by (address, module name, instance index) before emitting.
        instances: typing.List[_Instance] = []
        for module in svd_registermap.modules:
            addresses_bytes = module.instance_base_addresses_bytes
            for instance_index, address_bytes in enumerate(addresses_bytes):
                instances.append(
                    _Instance(
                        address_bytes,
                        module.name,
                        instance_index,
                        len(addresses_bytes),
                        module,
                    )
                )
        instances.sort(
            key=lambda instance: (
                instance.address_bytes,
                instance.module_name,
                instance.instance_index,
            )
        )

        peripheral_names: typing.Set[str] = set()
        for instance in instances:
            module = instance.module
            peripheral = ET.SubElement(peripherals, "peripheral")

            if instance.instance_count == 1:
                name = module.name
            else:
                name = "{0}{1}".format(module.name, instance.instance_index)
            if name in peripheral_names:
                raise ConfigurationError(
                    "Generated SVD peripheral name '{0}' from module "
                    "'{1}' collides with another peripheral.".format(
                        name, module.name
                    )
                )
            peripheral_names.add(name)
            ET.SubElement(peripheral, "name").text = _text(
                "module", module.name, name
            )

            if module.description:
                ET.SubElement(peripheral, "description").text = _text(
                    "module", module.name, module.description
                )

            ET.SubElement(peripheral, "baseAddress").text = hex(
                instance.address_bytes
            )

            _add_registers(peripheral, module)

        output_path = os.path.join(
            self.output_directory, "{0}.svd".format(registermap_name)
        )
        ET.indent(device)
        ET.ElementTree(device).write(
            output_path, encoding="utf-8", xml_declaration=True
        )
        self.created_files.append(output_path)
