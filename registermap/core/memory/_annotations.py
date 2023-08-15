#  Copyright (c) 2023 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.

"""Core type declarations relating to memory configuration."""

import typing

AddressIndex = typing.NewType("AddressIndex", int)
OptionalAddressIndex = typing.Optional[AddressIndex]

BitIndex = typing.NewType("BitIndex", int)
OptionalBitIndex = typing.Optional[BitIndex]

MemoryIndex = typing.NewType("MemoryIndex", int)
OptionalMemoryIndex = typing.Optional[MemoryIndex]
