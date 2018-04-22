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

import types

from .generic.description import CommonDescriptionParameterTests
from .generic.fieldInterval import CommonFieldIntervalTests
from .generic.fields import CommonFieldTests
from .generic.mode import CommonModeParameterTests
from .generic.name import CommonNameParameterTests
from .generic.public import CommonPublicParameterTests
from .generic.sizeBits import CommonSizeBitsTests
from .generic.summary import CommonSummaryParameterTests
from .generic.userDefinedParameters import CommonUserDefinedParameterTests
from .generic.yamlIo import CommonYamlIoTests


commonTests = [
    CommonDescriptionParameterTests.TestRegisterDescription,
    CommonFieldIntervalTests.TestRegisterDefaultFieldInterval,
    CommonFieldTests.TestRegisterFields,
    CommonFieldTests.TestFieldsMultipleRegisters,
    CommonModeParameterTests.TestRegisterMode,
    CommonNameParameterTests.TestRegisterName,
    CommonPublicParameterTests.TestRegisterPublic,
    CommonSizeBitsTests.TestRegisterSize,
    CommonSizeBitsTests.TestRegisterSizeBits,
    CommonSummaryParameterTests.TestRegisterSummary,
    CommonUserDefinedParameterTests.TestRegisterUserDefinedParameter,
    CommonYamlIoTests.TestRegisterYamlLoadSave,
    CommonYamlIoTests.TestRegisterYamlLoadSaveCanonicalId,
    CommonYamlIoTests.TestRegisterYamlParameters,
    CommonYamlIoTests.TestLoadSaveUserDefinedParameter,
]


def addCommonTestCases( UnderTestType, thisSuite ) :
    for thisTestCase in commonTests :
        thisTestCase.RegisterType = UnderTestType

        testMethods = [ x for x, y in thisTestCase.__dict__.items() if
                        (type( y ) == types.FunctionType) and x.startswith( 'test' ) ]

        for thisTest in testMethods :
            thisSuite.addTest( thisTestCase( thisTest ) )

    return thisSuite
