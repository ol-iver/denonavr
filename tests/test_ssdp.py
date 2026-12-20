#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for ssdp."""

import socket
from unittest import mock

import pytest

from denonavr.ssdp import (
    DenonAVRSSDP,
    async_send_ssdp_broadcast,
    async_send_ssdp_broadcast_ip,
    evaluate_scpd_xml,
)


def get_sample_content(filename):
    """Return sample content form file."""
    with open(f"tests/xml/{filename}", encoding="utf-8") as file:
        return file.read()


@pytest.mark.parametrize(
    "model,expected_device",
    [
        (
            "AVR-X1600H",
            {
                "friendlyName": "Denon AVR-X1600H",
                "host": "10.0.0.0",
                "manufacturer": "Denon",
                "modelName": "Denon AVR-X1600H",
                "serialNumber": "XXX",
            },
        )
    ],
)
def test_evaluate(model, expected_device):
    """Test that the discovered device looks like expected."""
    url = "https://10.0.0.0/denon"
    body = get_sample_content(f"{model}_upnp.xml")
    device = evaluate_scpd_xml(url, body)
    assert device == expected_device


@pytest.mark.asyncio
async def test_bind_error_returns_empty_set_and_closes_socket():
    """An adapter whose address cannot be bound yields no results."""
    sock = mock.Mock(spec=socket.socket)
    sock.bind.side_effect = OSError("Cannot assign requested address")
    with mock.patch("denonavr.ssdp.socket.socket", return_value=sock):
        assert await async_send_ssdp_broadcast_ip("10.0.0.1") == set()
    sock.close.assert_called_once()


@pytest.mark.asyncio
async def test_bind_error_does_not_abort_discovery():
    """A failing adapter does not raise out of the discovery."""
    sock = mock.Mock(spec=socket.socket)
    sock.bind.side_effect = OSError("Cannot assign requested address")
    with (
        mock.patch(
            "denonavr.ssdp.get_local_ips", return_value=["10.0.0.1", "10.0.0.2"]
        ),
        mock.patch("denonavr.ssdp.socket.socket", return_value=sock),
    ):
        assert await async_send_ssdp_broadcast() == set()
    assert sock.close.call_count == 2


def test_non_utf8_response_is_ignored_without_error():
    """A response that is not UTF-8 does not raise."""
    protocol = DenonAVRSSDP()
    protocol.datagram_received(b"HTTP/1.1 200 OK\r\nSERVER: \xff\xfe\r\n", ("", 0))
    assert protocol.urls == set()


def test_location_found_in_response_with_non_utf8_bytes():
    """The receiver URL is found even if another header is not UTF-8."""
    url = "http://10.0.0.2:60006/upnp/desc/aios_device/aios_device.xml"
    protocol = DenonAVRSSDP()
    protocol.datagram_received(
        b"HTTP/1.1 200 OK\r\nSERVER: \xff\r\nLOCATION: " + url.encode() + b"\r\n",
        ("", 0),
    )
    assert protocol.urls == {url}
