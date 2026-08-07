#  Copyright (c) 2026 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.


"""Define register map bit range element."""

import logging
import re

from ...exceptions import ParseError
from ...export.io import yaml
from ...export.io.yaml.parameters import encode as rye
from ...export.io.yaml.parameters import parse as ryp
from .. import interval as rmbi
from .._core import SizeObservedElement

log = logging.getLogger(__name__)


class BitRange(
    SizeObservedElement, yaml.Export, yaml.Import, rmbi.ClosedIntegerInterval
):
    """
    A representation of a closed interval of bit indices. The interval can be
    imported to, and exported from, a YAML file.
    """

    __yaml_name = "range"

    def __init__(self, value=None):
        super().__init__(value=value)

    @property
    def max_value(self):
        max_value = pow(2, self.number_bits) - 1

        return max_value

    @staticmethod
    def __calculate_number_bits(value):
        return max(value) - min(value) + 1

    @property
    def number_bits(self):
        interval = super().value
        if interval is None:
            return_value = 0
        else:
            return_value = max(interval) - min(interval) + 1
        return return_value

    @rmbi.ClosedIntegerInterval.value.setter
    def value(self, value):
        rmbi.ClosedIntegerInterval.value.fset(self, value)
        log.debug("Notifying of a bit range value change")
        self.size_change_notifier.notify_observers()

    @classmethod
    def from_yamlData(cls, yaml_data):
        bit_range = cls()
        good_result = bit_range.__decode_bit_range(yaml_data)

        if not good_result:
            raise ParseError(
                "Processing bit range data failed. Check log for details. "
                + repr(yaml_data)
            )

        return bit_range

    def __decode_bit_range(self, yaml_data):
        def record_value(value_data):
            nonlocal self

            if value_data == "None":
                self.__value = None
            else:
                range_data = value_data.strip("[").strip("]")
                tokens = re.split(r":", range_data)
                if len(tokens) != 2:
                    log.error("Range must have only two values: " + range_data)

                try:
                    value = [int(tokens[0]), int(tokens[1])]
                    self.value = value
                except ValueError:
                    log.error("Range must be integers: " + range_data)

        return ryp.stringParameter(
            yaml_data, self.__yaml_name, record_value, optional=False
        )

    def to_yamlData(self):
        value = (
            "[" + str(min(super().value)) + ":" + str(max(super().value)) + "]"
        )

        return rye.parameter(self.__yaml_name, value)
