#
# Copyright 2017 Russell Smiley
# SPDX-License-Identifier: MIT
#

from registermap.core._observable import Observable


class MockPreviousModule:
    def __init__(self, end_address=None):
        self.address_change_notifier = Observable()
        self.size_change_notifier = Observable()

        self.__end_address = end_address

    @property
    def end_address(self):
        return self.__end_address

    @end_address.setter
    def end_address(self, value):
        self.__end_address = value
        self.size_change_notifier.notify_observers()
