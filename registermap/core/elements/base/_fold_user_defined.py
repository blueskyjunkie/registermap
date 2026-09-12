#
# Copyright 2026 Russell Smiley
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
