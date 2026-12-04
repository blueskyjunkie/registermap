#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

"""Options for SVD export."""


class SvdOptions:
    """Command line options for the SVD export target."""

    def __init__(self) -> None:
        self.generator: type | None = None
        self.output: str | None = None
