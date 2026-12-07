#
# Copyright 2016 Russell Smiley
# SPDX-License-Identifier: MIT
#

import pytest

from registermap.core._observable import Observable, notify_or_restore
from registermap.core.observer import Observer


@pytest.fixture()
def observable_under_test() -> Observable:
    return Observable()


class TestObservable:
    def test_construct(self, observable_under_test):
        this_observable = Observable()

        assert this_observable.observers == []


class TestAddRemoveObservers:
    class MockObserver(Observer):
        def update(self, observable, arguments):
            pass

    def test_add_observer(self, observable_under_test):
        expected_observer = TestAddRemoveObservers.MockObserver()

        observable_under_test.add_observer(expected_observer)

        assert len(observable_under_test.observers) == 1
        assert observable_under_test.observers[0] == expected_observer

    def test_remove_observer(self, observable_under_test):
        expected_observer = TestAddRemoveObservers.MockObserver()

        observable_under_test.add_observer(expected_observer)

        assert len(observable_under_test.observers) == 1
        assert observable_under_test.observers[0] == expected_observer

        observable_under_test.remove_observer(expected_observer)

        assert len(observable_under_test.observers) == 0

    def test_remove_observers(self, observable_under_test):
        expected_number_observers = 4
        for i in range(0, expected_number_observers):
            observable_under_test.add_observer(
                TestAddRemoveObservers.MockObserver()
            )

        assert len(observable_under_test.observers) == expected_number_observers

        observable_under_test.remove_observers()

        assert len(observable_under_test.observers) == 0


class TestNotifyObservers:
    class MockObserver(Observer):
        def __init__(self):
            self.update_count = 0

        def update(self, source, arguments):
            self.update_count += 1

        @property
        def updated(self):
            return_value = False
            if self.update_count != 0:
                return_value = True

            return return_value

    def test_single_notification(self, observable_under_test):
        expected_observer = TestNotifyObservers.MockObserver()

        observable_under_test.add_observer(expected_observer)

        assert len(observable_under_test.observers) == 1
        assert observable_under_test.observers[0] == expected_observer

        observable_under_test.notify_observers()

        assert expected_observer.updated


class TestNotifyObserversBestEffort:
    class RecordingObserver(Observer):
        def __init__(self, name: str, calls: list) -> None:
            self.name = name
            self.calls = calls

        def update(self, source, arguments) -> None:
            self.calls.append(self.name)

    class RaisingObserver(RecordingObserver):
        def update(self, source, arguments) -> None:
            super().update(source, arguments)

            raise ValueError(self.name)

    def test_every_observer_is_updated_in_order_despite_failures(
        self, observable_under_test: Observable
    ) -> None:
        calls: list = []
        for observer_type, name in (
            (self.RaisingObserver, "first"),
            (self.RaisingObserver, "second"),
            (self.RecordingObserver, "third"),
        ):
            observable_under_test.add_observer(observer_type(name, calls))

        observable_under_test.notify_observers_best_effort("thing")

        assert calls == ["first", "second", "third"]

    def test_each_failure_is_logged_as_a_warning_with_its_exception(
        self,
        observable_under_test: Observable,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        for name in ("first", "second"):
            observable_under_test.add_observer(self.RaisingObserver(name, []))

        observable_under_test.notify_observers_best_effort("thing")

        assert [
            (x.levelname, "thing" in x.getMessage(), str(x.exc_info[1]))
            for x in caplog.records
            if x.exc_info
        ] == [("WARNING", True, "first"), ("WARNING", True, "second")]


class TestNotifyOrRestore:
    def test_success_does_not_restore_and_notifies_once(self):
        calls = []
        restored = []

        notify_or_restore(
            lambda: calls.append("notify"),
            lambda: restored.append(True),
            "thing",
        )

        assert calls == ["notify"]
        assert restored == []

    def test_failure_restores_renotifies_and_reraises_original(self):
        calls = []
        restored = []
        original = ValueError("rejected")

        def notify():
            calls.append("notify")
            if len(calls) == 1:
                raise original

        with pytest.raises(ValueError) as excinfo:
            notify_or_restore(notify, lambda: restored.append(True), "thing")

        assert excinfo.value is original
        assert restored == [True]
        assert calls == ["notify", "notify"]

    def test_renotify_failure_is_swallowed_original_propagates(self):
        original = ValueError("first")

        def notify():
            if not hasattr(notify, "seen"):
                notify.seen = True
                raise original
            raise RuntimeError("second")

        with pytest.raises(ValueError) as excinfo:
            notify_or_restore(notify, lambda: None, "thing")

        assert excinfo.value is original
