#
# Copyright 2016 Russell Smiley
# SPDX-License-Identifier: MIT
#

from registermap.core.observer import Observer


class MockObserver(Observer):
    def __init__(self):
        self.arguments = None
        self.update_count = 0

    @property
    def updated(self):
        is_updated = False
        if self.update_count != 0:
            is_updated = True
        return is_updated

    def update(self, source, arguments):
        self.update_count += 1
        self.arguments = arguments
