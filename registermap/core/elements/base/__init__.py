#
# Copyright 2017 Russell Smiley
# SPDX-License-Identifier: MIT
#

"""Define core register map element properties used by other elements."""

from ._element import ElementList  # noqa: F401
from ._fold_user_defined import fold_user_defined  # noqa: F401
from ._identity import IdentityElement  # noqa: F401
from ._observable import (  # noqa: F401
    AddressObservableInterface,
    SizeObservableInterface,
)
from ._parameter import (  # noqa: F401
    ConstraintsParameter,
    Parameter,
)
