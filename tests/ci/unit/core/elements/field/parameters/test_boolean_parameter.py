#
# Copyright 2017 Russell Smiley
# SPDX-License-Identifier: MIT
#

import pytest

from registermap.core.elements.field._parameters import BooleanParameter
from registermap.exceptions import ConfigurationError


class TestBooleanParameter:
    @pytest.fixture()
    def this_context(self):
        self.p = BooleanParameter("booleanParameter")
        assert self.p.value

    def test_data_assignment(self, this_context):
        self.p.value = False

        assert not self.p.value

    def test_non_bool_raises(self, this_context):
        with pytest.raises(
            ConfigurationError, match="^Must be specified as boolean"
        ):
            self.p.value = "true"
