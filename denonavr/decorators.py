#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
This module implements the REST API to Denon AVR receivers.

:copyright: (c) 2021 by Oliver Goetz.
:license: MIT, see LICENSE for more details.
"""

import inspect
import logging
from functools import wraps
from typing import Callable, Optional, TypeVar

import httpx
from asyncstdlib import lru_cache

from .exceptions import (
    AvrForbiddenError,
    AvrInvalidResponseError,
    AvrNetworkError,
    AvrRequestError,
    AvrTimoutError,
)

_LOGGER = logging.getLogger(__name__)

AnyT = TypeVar("AnyT")


def async_handle_receiver_exceptions(func: Callable[..., AnyT]) -> Callable[..., AnyT]:
    """Handle exceptions raised when calling a Denon AVR endpoint asynchronously."""

    @wraps(func)
    async def wrapper(*args, **kwargs):
        try:
            return await func(*args, **kwargs)
        except httpx.HTTPStatusError as err:
            _LOGGER.debug("HTTP status error on request %s: %s", err.request, err)
            # Separate handling of 403 errors
            if err.response.status_code == 403:
                raise AvrForbiddenError(
                    f"HTTPStatusError for {err.request.url}: {err}", err.request
                ) from err
            raise AvrRequestError(
                f"HTTPStatusError for {err.request.url}: {err}", err.request
            ) from err
        except httpx.TimeoutException as err:
            _LOGGER.debug("HTTP timeout exception on request %s: %s", err.request, err)
            raise AvrTimoutError(
                f"TimeoutException for {err.request.url}: {err}", err.request
            ) from err
        except httpx.NetworkError as err:
            _LOGGER.debug("Network error exception on request %s: %s", err.request, err)
            raise AvrNetworkError(
                f"NetworkError for {err.request.url}: {err}", err.request
            ) from err
        except httpx.RemoteProtocolError as err:
            _LOGGER.debug(
                "Remote protocol error exception on request %s",
                err.request,
            )
            raise AvrInvalidResponseError(
                f"RemoteProtocolError for {err.request.url}: {err}", err.request
            ) from err
        except httpx.TransportError as err:
            # Other transport errors, e.g. ProxyError or UnsupportedProtocol
            _LOGGER.debug(
                "Transport error exception on request %s: %s", err.request, err
            )
            raise AvrNetworkError(
                f"{type(err).__name__} for {err.request.url}: {err}", err.request
            ) from err
        except httpx.HTTPError as err:
            # Remaining errors, e.g. DecodingError or TooManyRedirects
            request = _request_of(err)
            url = request.url if request is not None else None
            _LOGGER.debug("HTTP error on request %s: %s", request, err)
            raise AvrRequestError(
                f"{type(err).__name__} for {url}: {err}", request
            ) from err

    return wrapper


def _request_of(err: httpx.HTTPError) -> Optional[httpx.Request]:
    """Return the request of an httpx error, or None if it has none."""
    try:
        return err.request
    except RuntimeError:
        return None


def cache_result(func: Callable[..., AnyT]) -> Callable[..., AnyT]:
    """
    Decorate a function to cache its results with an lru_cache of maxsize 32.

    The cache is only used if the "cache_id" keyword argument is set.
    """
    if inspect.signature(func).parameters.get("cache_id") is None:
        raise AttributeError(
            f"Function {func} does not have a 'cache_id' keyword parameter"
        )

    lru_decorator = lru_cache(maxsize=32)
    cached_func = lru_decorator(func)

    @wraps(func)
    async def wrapper(*args, **kwargs):
        if kwargs.get("cache_id") is None:
            return await func(*args, **kwargs)

        return await cached_func(*args, **kwargs)

    return wrapper
