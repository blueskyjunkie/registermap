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

from ..instance import RegisterInstance

from .commonTests import \
    copyCommonClasses


# Bind renamed copies of the common Register/RegisterInstance mixin test
# cases into this module's namespace so that standard class-based test
# discovery (pytest, unittest) finds and runs them directly. Previously this
# was done via the load_tests protocol, which nosetests didn't actually
# honour (it only ran load_tests itself as a single no-op test), so none of
# these common test cases were ever actually being executed.
for _commonTestCase in copyCommonClasses( RegisterInstance.__name__ ) :
    _commonTestCase.RegisterType = RegisterInstance
    globals()[ _commonTestCase.__name__ ] = _commonTestCase
del _commonTestCase
