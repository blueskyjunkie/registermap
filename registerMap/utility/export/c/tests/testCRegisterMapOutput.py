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

import io
import os
import unittest.mock

from registerMap import RegisterMap

from ..registerMap import Output as COutput


class TestCRegisterMapHeaderSource( unittest.TestCase ) :
    class OpenSideEffect :
        class WriteSideEffect :
            def __init__( self ) :
                self.text = list()


            def write( self, value ) :
                self.text.append( value )


        def __init__( self ) :
            self.modes = list()
            self.paths = list()
            self.writeSideEffect = TestCRegisterMapHeaderSource.OpenSideEffect.WriteSideEffect()

            self.mockStream = unittest.mock.MagicMock()
            self.mockStream.__enter__.return_value = self.writeSideEffect


        def __call__( self, path, mode ) :
            self.modes.append( mode )
            self.paths.append( path )

            return self.mockStream


    def setUp( self ) :
        self.outputDir = 'some/path'

        self.openSideEffect = TestCRegisterMapHeaderSource.OpenSideEffect()

        self.registerMap = RegisterMap()

        self.registerMap.memory.baseAddress = 0x20f0

        m1 = self.registerMap.addModule( 'm1' )
        r1 = m1.addRegister( 'r1' )
        r1.addField( 'f1', (0, 11) )

        m2 = self.registerMap.addModule( 'm2' )
        r2 = m2.addRegister( 'r2' )
        r2.addField( 'f2', (0, 4) )

        m3 = self.registerMap.addModule( 'm3' )
        r3 = m3.addRegister( 'r3' )
        r3.addField( 'f3', (4, 6) )


    def testSimpleHeader( self ) :
        expectedHeaderLines = [
            '/*\n'
            ' *\n'
            ' * myRegisterMap\n'
            ' *\n'
            ' *\n'
            ' */\n'
            '\n'
            '#ifndef MYREGISTERMAP_H\n'
            '#define MYREGISTERMAP_H\n'
            '\n'
            '#include "myRegisterMap/externMacro.h"\n'
            '#include "myRegisterMap/memory/memory.h"\n'
            '\n'
            '#include "myRegisterMap/modules/m1.h"\n'
            '#include "myRegisterMap/modules/m2.h"\n'
            '#include "myRegisterMap/modules/m3.h"\n'
            '\n'
            '\n'
            'MYREGISTERMAP_OPEN_EXTERN_C\n'
            '\n'
            'struct myRegisterMap_t\n'
            '{\n'
            '  struct m1_t m1;\n'
            '  struct m2_t m2;\n'
            '  struct m3_t m3;\n'
            '};\n'
            '\n'
            '\n'
            '// Declare the register map instance for users.\n'
            'extern struct MemorySpace_t myRegisterMap_memory;\n'
            'extern struct myRegisterMap_t myRegisterMap;\n'
            '\n'
            'MYREGISTERMAP_CLOSE_EXTERN_C\n'
            '\n'
            '#endif'
        ]

        with unittest.mock.patch(
                'registerMap.utility.export.c.registerMap.OutputBase._OutputBase__validateOutputDirectory' ), \
             unittest.mock.patch( 'registerMap.utility.export.c.registerMap.Output._Output__createDirectories' ), \
             unittest.mock.patch(
                 'registerMap.utility.export.c.registerMap.Output._Output__createModuleFiles' ), \
             unittest.mock.patch(
                 'registerMap.utility.export.c.registerMap.Output._Output__createExternMacroHeader' ), \
             unittest.mock.patch(
                 'registerMap.utility.export.c.registerMap.Output._Output__createMemoryHeader' ), \
             unittest.mock.patch(
                 'registerMap.utility.export.c.registerMap.Output._Output__createRegisterMapSource' ), \
             unittest.mock.patch( 'registerMap.utility.export.c.registerMap.open',
                                  side_effect = self.openSideEffect ) :
            outputUnderTest = COutput( self.outputDir )

            # Mock created directory paths
            outputUnderTest.includePath = 'some/include'
            outputUnderTest.sourceDirectory = 'some/source'

            outputUnderTest.generate( self.registerMap, 'myRegisterMap' )

        self.assertEqual( 1, len( self.openSideEffect.paths ) )
        self.assertEqual( 1, len( self.openSideEffect.modes ) )

        self.assertEqual( expectedHeaderLines, self.openSideEffect.writeSideEffect.text )


    def testSource( self ) :
        expectedSourceLines = [
            '/*\n'
            ' *\n'
            ' * myRegisterMap\n'
            ' *\n'
            ' *\n'
            ' */\n'
            '\n'
            '#include "myRegisterMap/externMacro.h"\n'
            '#include "myRegisterMap/registerMap.h"\n'
            '#include "myRegisterMap/memory/memory.h"\n'
            '\n'
            '\n'
            'MYREGISTERMAP_OPEN_EXTERN_C\n'
            '\n'
            '#ifdef OFF_TARGET_MEMORY\n'
            '\n'
            'struct MemorySpace_t myRegisterMap_memory = {\n'
            '  .allocated_memory_span = 4,\n'
            '};\n'
            '\n'
            '#else\n'
            '\n'
            'struct MemorySpace_t myRegisterMap_memory = {\n'
            '  .allocated_memory_span = 4,\n'
            '  .base = ( uint_least8_t* const ) 0x20f0,\n'
            '};\n'
            '\n'
            '#endif\n'
            '\n'
            'struct myRegisterMap_t myRegisterMap = {\n'
            '  .m1 = {\n'
            '    .r1 = ( r1_t* const )( myRegisterMap_memory.base + 0x0 ),\n'
            '  },\n'
            '\n'
            '  .m2 = {\n'
            '    .r2 = ( r2_t* const )( myRegisterMap_memory.base + 0x2 ),\n'
            '  },\n'
            '\n'
            '  .m3 = {\n'
            '    .r3 = ( r3_t* const )( myRegisterMap_memory.base + 0x3 ),\n'
            '  },\n'
            '};\n'
            '\n'
            'MYREGISTERMAP_CLOSE_EXTERN_C'
        ]

        with unittest.mock.patch(
                'registerMap.utility.export.c.registerMap.OutputBase._OutputBase__validateOutputDirectory' ), \
             unittest.mock.patch( 'registerMap.utility.export.c.registerMap.Output._Output__createDirectories' ), \
             unittest.mock.patch(
                 'registerMap.utility.export.c.registerMap.Output._Output__createModuleFiles' ), \
             unittest.mock.patch(
                 'registerMap.utility.export.c.registerMap.Output._Output__createMemoryHeader' ), \
             unittest.mock.patch(
                 'registerMap.utility.export.c.registerMap.Output._Output__createExternMacroHeader' ), \
             unittest.mock.patch(
                 'registerMap.utility.export.c.registerMap.Output._Output__createRegisterMapHeader' ), \
             unittest.mock.patch( 'registerMap.utility.export.c.registerMap.open',
                                  side_effect = self.openSideEffect ) :
            outputUnderTest = COutput( self.outputDir )

            # Mock created directory paths
            outputUnderTest.includePath = 'some/include'
            outputUnderTest.sourceDirectory = 'some/source'

            outputUnderTest.generate( self.registerMap, 'myRegisterMap' )

        self.assertEqual( expectedSourceLines, self.openSideEffect.writeSideEffect.text )


class TestCppOutputAttributes( unittest.TestCase ) :
    def testBadDirRaises( self ) :
        outputDir = 'some/path'

        with unittest.mock.patch( 'registerMap.utility.export.base.registerMap.os.path.isdir',
                                  return_value = False ) :
            with self.assertRaisesRegex( RuntimeError, '^Output directory is not a directory' ) :
                COutput( outputDir )


    def testTemplateDir( self ) :
        outputDir = 'some/path'

        here = os.path.dirname( __file__ )
        expectedValue = os.path.realpath( os.path.abspath( os.path.join( here, '..', 'templates', 'idiomatic' ) ) )

        with unittest.mock.patch( 'registerMap.utility.export.base.registerMap.os.path.isdir',
                                  return_value = True ) :
            outputUnderTest = COutput( outputDir )
            actualValue = outputUnderTest.templateDirectory

        self.assertEqual( expectedValue, actualValue )


    def testInitialCreatedDirectories( self ) :
        outputDir = 'some/path'

        with unittest.mock.patch( 'registerMap.utility.export.base.registerMap.os.path.isdir',
                                  return_value = True ) :
            outputUnderTest = COutput( outputDir )

            self.assertEqual( list(), outputUnderTest.createdDirectories )


    def testInitialCreatedFiles( self ) :
        outputDir = 'some/path'

        with unittest.mock.patch( 'registerMap.utility.export.base.registerMap.os.path.isdir',
                                  return_value = True ) :
            outputUnderTest = COutput( outputDir )

            self.assertEqual( list(), outputUnderTest.createdFiles )


class TestCppOutputGenerated( unittest.TestCase ) :
    class OpenSideEffect :
        def __init__( self ) :
            self.paths = list()


        def __call__( self, path, mode ) :
            self.paths.append( path )

            return io.StringIO()


    def setUp( self ) :
        self.registerMap = RegisterMap()

        self.registerMap.addModule( 'm1' )
        self.registerMap.addModule( 'm2' )
        self.registerMap.addModule( 'm3' )

        self.mockOpenSideEffect = TestCppOutputGenerated.OpenSideEffect()

        with unittest.mock.patch( 'registerMap.utility.export.base.registerMap.os.path.isdir',
                                  return_value = True ) :
            self.outputUnderTest = COutput( 'some/path' )


    def testGeneratedOutput( self ) :
        # Test that the expected set of files are output by the generator.
        expectedRegisterMapName = 'registerMapName'
        expectedCreatedDirectories = [
            os.path.join( self.outputUnderTest.outputDirectory, 'include', expectedRegisterMapName, 'memory' ),
            os.path.join( self.outputUnderTest.outputDirectory, 'include', expectedRegisterMapName, 'modules' ),
            os.path.join( self.outputUnderTest.outputDirectory, 'source' ),
        ]
        expectedCreatedFiles = {
            os.path.join( expectedCreatedDirectories[ 0 ], 'memory.h' ),
            os.path.join( expectedCreatedDirectories[ 1 ], 'm1.h' ),
            os.path.join( expectedCreatedDirectories[ 1 ], 'm2.h' ),
            os.path.join( expectedCreatedDirectories[ 1 ], 'm3.h' ),
            os.path.join( self.outputUnderTest.outputDirectory, 'include', expectedRegisterMapName,
                          'registerMap.h' ),
            os.path.join( self.outputUnderTest.outputDirectory, 'include', expectedRegisterMapName,
                          'externMacro.h' ),
            os.path.join( expectedCreatedDirectories[ 2 ], 'registerMapName.c' ),
        }
        with unittest.mock.patch( 'registerMap.utility.export.c.registerMap.os.makedirs' ), \
             unittest.mock.patch( 'registerMap.utility.export.c.registerMap.open',
                                  side_effect = self.mockOpenSideEffect ) :
            self.outputUnderTest.generate( self.registerMap, expectedRegisterMapName )

        actualCreatedDirectories = set( self.outputUnderTest.createdDirectories )
        actualCreatedFiles = set( self.outputUnderTest.createdFiles )

        self.assertEqual( set( expectedCreatedDirectories ), actualCreatedDirectories )
        self.assertEqual( expectedCreatedFiles, actualCreatedFiles )
        self.assertEqual( expectedCreatedFiles, set( self.mockOpenSideEffect.paths ) )


if __name__ == '__main__' :
    unittest.main()
