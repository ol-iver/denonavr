#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unit tests for caching of the Deviceinfo.xml response."""

from pathlib import Path

import httpx
import pytest

from denonavr.api import DenonAVRApi
from denonavr.exceptions import AvrInvalidResponseError
from denonavr.foundation import DenonAVRDeviceInfo
from denonavr.input import DenonAVRInput

# pylint: disable=protected-access

XML_DIR = Path(__file__).parent / "xml"


@pytest.mark.asyncio
async def test_malformed_deviceinfo_is_not_cached_forever():
    """A single malformed Deviceinfo.xml response must not break later updates."""
    good = (XML_DIR / "AV7703-Deviceinfo-8080.xml").read_bytes()
    responses = [b"<Device_Info>\x01<broken", good]
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, content=responses[min(len(requests), 2) - 1])

    api = DenonAVRApi(host="192.0.2.1")
    api.httpx_async_client.client_getter = lambda: httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    )
    device = DenonAVRDeviceInfo(api=api, zone="Main")
    receiver_input = DenonAVRInput(device=device)

    with pytest.raises(AvrInvalidResponseError):
        await receiver_input.async_get_sources_deviceinfo()

    sources = await receiver_input.async_get_sources_deviceinfo()
    assert sources
    assert len(requests) == 2

    # A good response is still cached.
    await receiver_input.async_get_sources_deviceinfo()
    assert len(requests) == 2
