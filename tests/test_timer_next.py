from unittest import TestCase, mock
from vaultwarden_oci import operations


class TimerNextTests(TestCase):
    def next(self, stdout, code=0):
        result = mock.Mock(returncode=code, stdout=stdout)
        with mock.patch.object(operations.subprocess, "run", return_value=result), mock.patch.object(operations.time, "time_ns", return_value=1797850000 * 10**9), mock.patch.object(operations.time, "clock_gettime_ns", return_value=100 * 10**9):
            return operations._timer_next_event(operations.TIMER_UNITS[0])

    def test_monotonic_deadline_converted(self):
        self.assertEqual(self.next("t 0\nt 160000000\nb false\n"), "Mon 2026-12-21 10:47:40 UTC")

    def test_calendar_deadline_and_earliest(self):
        value = self.next("t 1797850030000000\nt 160000000\nb false\n")
        self.assertEqual(value, self.next("t 1797850030000000\nt 18446744073709551615\nb false\n"))
        self.assertIsNotNone(value)

    def test_missing_and_unavailable_are_unknown(self):
        for value in ("t 0\nt 18446744073709551615\nb false\n", "not a timer deadline"):
            self.assertIsNone(self.next(value))
        self.assertIsNone(self.next("", code=1))
