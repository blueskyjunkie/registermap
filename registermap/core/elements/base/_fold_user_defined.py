#
# Copyright 2026 Russell Smiley
# SPDX-License-Identifier: MIT
#

"""Shared helper for folding flattened legacy keys into userDefined.

This module provides a single implementation for the decode-time step of folding
flattened legacy top-level keys back into a nested userDefined dict, undoing
an earlier flattening before a pydantic model's model_validate() call.

See specs/system/004-io-model-migration/ RM5.4 for context.
"""

import typing

import pydantic


def fold_user_defined(
    model_class: typing.Type[pydantic.BaseModel], data: dict
) -> dict:
    """Fold unrecognized keys into userDefined for pydantic model validation.

    Separates known model fields (by name and alias) from unknown keys that
    will become user parameters. Known fields and underscore-prefixed keys
    stay at the top level; unknown keys are merged into a userDefined dict.

    Args:
        model_class: The pydantic BaseModel class (e.g., FieldData,
            RegisterData).
        data: The input dict to fold.

    Returns:
        A new dict with unknown keys moved into userDefined (if any exist).
    """
    # Build set of known keys: field names + their aliases + "userDefined"
    known = set(model_class.model_fields.keys())
    known |= {
        f.alias
        for f in model_class.model_fields.values()
        if f.alias is not None
    }
    known.add("userDefined")

    # Separate known keys (and underscored keys) from unknown keys
    folded: dict = {}
    user_defined: dict = dict(data.get("userDefined") or {})
    for key, value in data.items():
        if key == "userDefined":
            continue
        if key in known or key.startswith("_"):
            folded[key] = value
        else:
            user_defined[key] = value

    # Only include userDefined in result if it has content
    if user_defined:
        folded["userDefined"] = user_defined

    return folded
