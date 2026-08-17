#
# Copyright 2017 Russell Smiley
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <http://www.gnu.org/licenses/>.
#

import logging
from typing import Any, Callable

from .....exceptions import ParseError

log = logging.getLogger(__name__)


def boolean_parameter(
    yaml_data: dict[str, Any],
    key_name: str,
    record_value: Callable[[bool], None],
    optional: bool = False,
) -> bool:
    value = None

    good_result = True
    if key_name in yaml_data:
        value = bool(yaml_data[key_name])
        record_value(value)
    elif optional:
        log.debug("Yaml data does not specify an optional " + key_name)
        good_result = False
    else:
        raise ParseError(
            "Yaml data does not specify a " + key_name + ". " + repr(yaml_data)
        )

    return good_result


def string_parameter(
    yaml_data: dict[str, Any],
    key_name: str,
    record_value: Callable[[str], None],
    optional: bool = False,
) -> bool:
    value = None

    good_result = True
    if key_name in yaml_data:
        value = str(yaml_data[key_name])
        record_value(value)
    elif optional:
        log.debug("Yaml data does not specify an optional " + key_name)
        good_result = False
    else:
        raise ParseError(
            "Yaml data does not specify a " + key_name + ". " + repr(yaml_data)
        )

    return good_result


def integer_parameter(
    yaml_data: dict[str, Any],
    key_name: str,
    record_value: Callable[..., None],
    optional: bool = False,
    none_valid: bool = False,
    use_name: bool = False,
) -> bool:
    """
    Parse yaml data for an integer value.

    :param yaml_data: Source yaml data. :param key_name: Parameter name. :param
    record_value: Function to record the parameter value. :param optional: The
    parameter is optional, so no error state if parameter is not present. :param
    none_valid: The parameter value can be None.

    :return: Error state of parameter parsing.
    """
    value = None

    good_result = True
    if key_name in yaml_data:
        try:
            value = int(yaml_data[key_name])
            if use_name:
                record_value(key_name, value)
            else:
                record_value(value)
        except ValueError:
            log.error(
                "Yaml parameter "
                + key_name
                + " must be an integer. "
                + repr(yaml_data)
            )
            good_result = False
        except TypeError as e:
            if "NoneType" not in str(e):
                log.error(
                    "Yaml parameer "
                    + key_name
                    + " must be an integer. "
                    + repr(yaml_data)
                )
                good_result = False
            elif not none_valid:
                # Report an error for None value.
                log.error(
                    "Yaml parameer "
                    + key_name
                    + " must be an integer. "
                    + repr(yaml_data)
                )
                good_result = False
    elif optional:
        log.debug(" Yaml data does not specify an optional " + key_name)
    else:
        log.error(
            "Yaml data does not specify a " + key_name + ". " + repr(yaml_data)
        )
        good_result = False

    return good_result


def complex_parameter(
    yaml_data: dict[str, Any],
    key_name: str,
    do_parsing_action: Callable[[Any], bool],
    optional: bool = False,
) -> bool:
    good_result = True
    if key_name in yaml_data:
        good_result = do_parsing_action(yaml_data[key_name])

        if not good_result:
            raise ParseError(
                "Incorrectly specified " + key_name + ". " + repr(yaml_data)
            )
    elif optional:
        log.debug("Yaml data does not specify an optional " + key_name)
        good_result = False
    else:
        raise ParseError(
            "Yaml data does not specify " + key_name + "." + repr(yaml_data)
        )

    return good_result
