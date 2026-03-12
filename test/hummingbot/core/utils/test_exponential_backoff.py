"""
Tests for async_retry_with_backoff decorator with exponential backoff.

TDD tests for EXEC-03: Retry logic with exponential backoff.
"""

import asyncio
import time
import unittest
from unittest.mock import MagicMock, AsyncMock

from hummingbot.core.utils.async_retry import async_retry_with_backoff, AllTriesFailedException


class TestAsyncRetryWithBackoff(unittest.TestCase):
    """Test async_retry_with_backoff decorator with exponential backoff."""

    def test_first_retry_waits_base_interval(self):
        """Test: First retry waits 1 second (base_interval)."""
        wait_times = []

        @async_retry_with_backoff(retry_count=2, base_interval=1.0, max_interval=16.0)
        async def failing_fn():
            wait_times.append(time.time())
            raise ValueError("test error")

        start = time.time()
        try:
            asyncio.run(failing_fn())
        except AllTriesFailedException:
            pass

        # First attempt at start, second attempt after ~1s
        self.assertEqual(len(wait_times), 2)
        first_interval = wait_times[1] - wait_times[0]
        # Allow some tolerance for test execution time
        self.assertGreaterEqual(first_interval, 0.9)
        self.assertLess(first_interval, 1.5)

    def test_retry_intervals_double_exponentially(self):
        """Test: Retry intervals double: 1s, 2s, 4s, 8s, 16s."""
        wait_times = []

        # Use smaller intervals for faster testing
        @async_retry_with_backoff(retry_count=4, base_interval=0.05, max_interval=0.4)
        async def failing_fn():
            wait_times.append(time.time())
            raise ValueError("test error")

        try:
            asyncio.run(failing_fn())
        except AllTriesFailedException:
            pass

        # Should have 4 attempts
        self.assertEqual(len(wait_times), 4)

        # Calculate intervals
        intervals = [wait_times[i + 1] - wait_times[i] for i in range(len(wait_times) - 1)]

        # Expected intervals: 0.05, 0.10, 0.20 (doubling)
        # Each interval should be roughly double the previous
        for i in range(1, len(intervals)):
            ratio = intervals[i] / intervals[i - 1]
            # Allow tolerance: ratio should be between 1.5 and 2.5
            self.assertGreaterEqual(ratio, 1.5, f"Interval {i} not doubling: {intervals}")
            self.assertLessEqual(ratio, 2.5, f"Interval {i} not doubling: {intervals}")

    def test_interval_capped_at_max_interval(self):
        """Test: Interval capped at max_interval (16s)."""
        wait_times = []

        # Use small base and max for fast testing
        # With base=0.02, max=0.05: intervals would be 0.02, 0.04, 0.08, 0.16...
        # But capped at 0.05
        @async_retry_with_backoff(retry_count=5, base_interval=0.02, max_interval=0.05)
        async def failing_fn():
            wait_times.append(time.time())
            raise ValueError("test error")

        try:
            asyncio.run(failing_fn())
        except AllTriesFailedException:
            pass

        # Calculate intervals
        intervals = [wait_times[i + 1] - wait_times[i] for i in range(len(wait_times) - 1)]

        # Later intervals should be capped at max_interval (0.05)
        # After interval 2 (0.04s), intervals should cap at 0.05
        for i in range(2, len(intervals)):
            # Should be close to max_interval (0.05), not 0.08 or 0.16
            self.assertLess(intervals[i], 0.07, f"Interval {i} exceeds max: {intervals[i]}")

    def test_all_tries_failed_exception_raised(self):
        """Test: AllTriesFailedException raised after all retries fail."""
        call_count = 0

        @async_retry_with_backoff(retry_count=3, base_interval=0.01, max_interval=0.04)
        async def failing_fn():
            nonlocal call_count
            call_count += 1
            raise ValueError("test error")

        with self.assertRaises(AllTriesFailedException) as context:
            asyncio.run(failing_fn())

        # Verify all retries were attempted
        self.assertEqual(call_count, 3)
        # Verify exception message
        self.assertIn("3 retries failed", str(context.exception))
        self.assertIn("failing_fn", str(context.exception))

    def test_success_on_retry_returns_value(self):
        """Test: Successful retry returns the expected value."""
        call_count = 0

        @async_retry_with_backoff(retry_count=3, base_interval=0.01)
        async def eventually_succeeds():
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise ValueError("temporary error")
            return "success"

        result = asyncio.run(eventually_succeeds())

        self.assertEqual(result, "success")
        self.assertEqual(call_count, 2)

    def test_immediate_success_no_retry(self):
        """Test: Successful first attempt returns immediately without retry."""
        call_count = 0

        @async_retry_with_backoff(retry_count=3, base_interval=0.01)
        async def succeeds_immediately():
            nonlocal call_count
            call_count += 1
            return "immediate success"

        result = asyncio.run(succeeds_immediately())

        self.assertEqual(result, "immediate success")
        self.assertEqual(call_count, 1)

    def test_non_retryable_exception_raises_immediately(self):
        """Test: Exceptions not in exception_types raise immediately."""
        call_count = 0

        @async_retry_with_backoff(
            retry_count=3,
            base_interval=0.01,
            exception_types=[ValueError]  # Only retry ValueError
        )
        async def raises_type_error():
            nonlocal call_count
            call_count += 1
            raise TypeError("non-retryable error")

        with self.assertRaises(TypeError):
            asyncio.run(raises_type_error())

        # Should only have been called once (no retry)
        self.assertEqual(call_count, 1)

    def test_raise_exp_false_returns_none(self):
        """Test: When raise_exp=False, returns None instead of raising."""
        @async_retry_with_backoff(retry_count=2, base_interval=0.01, raise_exp=False)
        async def failing_fn():
            raise ValueError("test error")

        result = asyncio.run(failing_fn())

        self.assertIsNone(result)


if __name__ == "__main__":
    unittest.main()
