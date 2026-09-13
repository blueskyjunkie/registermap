#
# Copyright 2018 Russell Smiley
#
# This file is part of registerMap.
#
# registerMap is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# registerMap is distributed in the hope that it will be useful
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with registerMap.  If not, see <http://www.gnu.org/licenses/>.
#

import pytest

from registermap.core.constraints._constraint_table import ConstraintTable
from registermap.core.elements.base import (
    ConstraintsParameter,
    Parameter,
)
from registermap.core.memory import MemoryConfiguration
from registermap.core.observer import Observer


class MockObserver(Observer):
    def __init__(self):
        super().__init__()

        self.value = None

    def update(self, subject, arguments):
        self.value = subject.value


class TestObserveParameter:
    @pytest.fixture()
    def this_context(self):
        self.parameter_under_test = Parameter(value=6.6626)

        self.observer = MockObserver()

        self.parameter_under_test.add_observer(self.observer)

    def test_value_change_notifies(self, this_context):
        assert self.parameter_under_test.value != self.observer.value

        self.parameter_under_test.value = 3.14

        assert self.parameter_under_test.value == self.observer.value


class TestParameter:
    def test_initialization(self):
        expected_name = "someName"
        expected_value = 31415
        p = Parameter(expected_name, expected_value)

        assert p.name == expected_name
        assert p.value == expected_value


class TestConstraintsParameter:
    @pytest.fixture()
    def this_context(self):
        self.memory = MemoryConfiguration()

    def test_initialization(self, this_context):
        p = ConstraintsParameter(self.memory)

        assert p.name == "constraints"
        assert isinstance(p.value, ConstraintTable)
