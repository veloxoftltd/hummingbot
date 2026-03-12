"""
Tools for running asynchronous functions multiple times.
"""

__all__ = [
    "AllTriesFailedException",
    "async_retry",
    "async_retry_with_backoff",
]

import asyncio
import functools
import logging
from typing import Any, Dict, List, Optional, Type


class AllTriesFailedException(EnvironmentError):
    pass


def async_retry_with_backoff(
    retry_count: int = 5,
    exception_types: List[Type[Exception]] = [Exception],
    logger: logging.Logger = logging.getLogger("retry"),
    base_interval: float = 1.0,
    max_interval: float = 16.0,
    raise_exp: bool = True
):
    """
    Async retry decorator with exponential backoff.

    Per user decision for EXEC-03:
    - 5 retries with exponential backoff (1s, 2s, 4s, 8s, 16s)
    - After all retries fail: halt bot with critical alert

    Args:
        retry_count: Maximum retry attempts (default 5)
        exception_types: Exceptions that trigger retry
        logger: Logger for retry messages
        base_interval: Initial wait time in seconds (default 1.0)
        max_interval: Maximum wait time in seconds (default 16.0)
        raise_exp: Raise AllTriesFailedException if all retries fail

    Example:
        @async_retry_with_backoff(retry_count=5, base_interval=1.0)
        async def connect_to_exchange():
            ...
    """
    def decorator(fn):
        @functools.wraps(fn)
        async def retry_with_backoff(*args, **kwargs):
            last_exception: Optional[Exception] = None

            for attempt in range(1, retry_count + 1):
                try:
                    return await fn(*args, **kwargs)
                except tuple(exception_types) as exc:
                    last_exception = exc
                    # Calculate backoff interval: 2^(attempt-1) * base, capped at max
                    interval = min(base_interval * (2 ** (attempt - 1)), max_interval)
                    logger.warning(
                        f"Retry {attempt}/{retry_count} for {fn.__name__} "
                        f"after {interval:.1f}s: {type(exc).__name__}: {exc}"
                    )
                    if attempt < retry_count:
                        await asyncio.sleep(interval)
                except Exception as exc:
                    # Non-retryable exception, re-raise immediately
                    raise

            # All retries exhausted
            if raise_exp:
                logger.error(
                    f"All {retry_count} retries failed for {fn.__name__}. "
                    f"Last error: {last_exception}"
                )
                raise AllTriesFailedException(
                    f"All {retry_count} retries failed for {fn.__name__}"
                ) from last_exception
            else:
                logger.error(
                    f"All {retry_count} retries failed for {fn.__name__}. "
                    f"Returning None. Last error: {last_exception}"
                )
                return None

        return retry_with_backoff
    return decorator


def async_retry(retry_count: int = 2,
                exception_types: List[Type[Exception]] = [Exception],
                logger: logging.Logger = logging.getLogger("retry"),
                stats: Dict[str, int] = None,
                raise_exp: bool = True,
                retry_interval: float = 0.5
                ):
    """
    A decorator for async functions that will retry a function x times, where x is retry_count.

    :param retry_count: Number of retries
    :param exception_types: All exceptions trigger retry, but exceptions in the list also get logging
    :param logger: if raise_exp is false then log the last exception instead of raising it
    :param stats:
    :param raise_exp: raise an exception if all retries failed, otherwise log the last exception
    :param retry_interval: time to wait between retries
    """
    def decorator(fn):
        @functools.wraps(fn)
        async def retry(*args, _stats=stats, **kwargs):
            last_exception: Optional[Exception] = None
            for count in range(1, retry_count + 1):
                try:
                    additional_params: Dict[str, Any] = {}
                    fn_kwargs = {**additional_params, **kwargs}
                    return await fn(*args, **fn_kwargs)

                except tuple(exception_types) as exc:
                    last_exception = exc
                    logger.info(f"Exception raised for {last_exception}: {fn.__name__}. Retrying {count}/{retry_count} times.")
                    if _stats is not None and type(_stats) is dict:
                        metric_name: str = f"retry.{fn.__name__}.count"
                        if metric_name not in _stats:
                            _stats[metric_name] = 1
                        else:
                            _stats[metric_name] += 1
                except Exception as exc:
                    last_exception = exc
                    raise
                await asyncio.sleep(retry_interval)
            if raise_exp:
                raise AllTriesFailedException() from last_exception
            else:
                logger.info(f"Last exception raised for {repr(last_exception)}: {fn.__name__}. aborting.")
        return retry

    return decorator
