#
# Copyright 2017 Russell Smiley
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

def isOverlap( interval1, interval2 ) :
    if (max( interval1.value ) >= min( interval2.value )) \
            and (max( interval1.value ) <= max( interval2.value )) :
        return True
    elif (min( interval1.value ) <= max( interval2.value )) \
            and (min( interval1.value ) >= min( interval2.value )) :
        return True
    elif (min( interval2.value ) <= max( interval1.value )) \
            and (min( interval2.value ) >= min( interval1.value )) :
        return True

    return False
