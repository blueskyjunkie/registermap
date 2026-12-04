#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

"""Validate derived Rust identifier uniqueness and validity."""

import typing

from .filters import pascal_case


def _validate_scope(
    names: list[str],
    scope_label: str,
) -> None:
    """
    Validate that derived Rust identifiers (pascal_case) are unique and valid
    within a scope.

    Raises RuntimeError if:
    - Two siblings have the same derived identifier (collision)
    - A derived identifier is not a valid Rust identifier

    Args:
        names: List of names to validate in this scope.
        scope_label: Singular label for the scope (e.g., "Module",
            "Register", "Field").
    """
    identifiers: dict[str, str] = {}
    for name in names:
        derived = pascal_case(name)

        # Check validity
        if not derived.isidentifier():
            raise RuntimeError(
                f"{scope_label} '{name}' derives invalid Rust "
                f"identifier '{derived}'"
            )

        # Check collision
        if derived in identifiers:
            raise RuntimeError(
                f"{scope_label} names '{identifiers[derived]}' "
                f"and '{name}' both derive identifier '{derived}'"
            )

        identifiers[derived] = name


def validate_identifiers(register_map: typing.Any) -> None:
    """
    Validate that derived Rust identifiers (pascal_case) are unique and valid
    within each scope: modules, registers within a module, and fields within
    a register.

    Raises RuntimeError if:
    - Two siblings have the same derived identifier (collision)
    - A derived identifier is not a valid Rust identifier

    Args:
        register_map: A RegisterMap instance (Rust view) with .modules,
            each module has .name and .registers, each register has .name
            and .fields, each field has .name.
    """
    # Validate modules
    _validate_scope(
        [module.name for module in register_map.modules],
        "Module",
    )

    # Validate registers within each module and fields within each register
    for module in register_map.modules:
        _validate_scope(
            [register.name for register in module.registers],
            "Register",
        )

        for register in module.registers:
            _validate_scope(
                [field.name for field in register.fields],
                "Field",
            )
