"""Client for the web interface of SICCOM mini Flowatch 3 WiFi condensate pumps.

The pumps form their own Wi-Fi mesh. Each one serves three JSON pages, and every
page names the pump it describes (PumpName), because a pump's web interface can
be switched to show another pump of the mesh. Results are therefore grouped by
that name, never by the address that answered. This module has no Home
Assistant imports so it can be tested on its own.
"""

from __future__ import annotations

import asyncio
import ipaddress
import json
import logging
from dataclasses import dataclass, field
from typing import Any

import aiohttp

_LOGGER = logging.getLogger(__name__)

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)
PAGE_HOME = "Home_PumpDisplay.cgi"
PAGE_COUNTERS = "maintenances/MntCounters_PumpDisplay.cgi"
PAGE_ALARMS = "maintenances/MntAlarms_PumpDisplay.cgi"
PAGES = (PAGE_HOME, PAGE_COUNTERS, PAGE_ALARMS)
REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=6, sock_connect=2)


@dataclass
class Pump:
    """Merged data of one pump, from whichever addresses described it."""

    name: str
    mac: str | None = None
    hosts: set[str] = field(default_factory=set)
    home: dict[str, Any] = field(default_factory=dict)
    counters: dict[str, Any] = field(default_factory=dict)
    alarms: dict[str, Any] = field(default_factory=dict)


def parse_hosts(spec: str) -> list[str]:
    """Expand '192.168.255.1-10, 192.168.255.20' into a list of addresses."""
    hosts: list[str] = []
    for item in (part.strip() for part in spec.split(",")):
        if not item:
            continue
        if "-" in item:
            first, last = item.split("-", 1)
            start = ipaddress.IPv4Address(first.strip())
            if "." in last:
                end = ipaddress.IPv4Address(last.strip())
            else:
                end = ipaddress.IPv4Address(f"{first.rsplit('.', 1)[0]}.{last.strip()}")
            if end < start:
                raise ValueError(f"empty range: {item}")
            hosts.extend(str(ipaddress.IPv4Address(n)) for n in range(int(start), int(end) + 1))
        else:
            hosts.append(str(ipaddress.IPv4Address(item)))
    if not hosts:
        raise ValueError("no addresses")
    return hosts


async def fetch_page(session: aiohttp.ClientSession, host: str, page: str) -> dict[str, Any] | None:
    """Return the page as a dict, or None if the host does not answer like a pump."""
    url = f"http://{host}/{page}"
    try:
        async with session.get(url, timeout=REQUEST_TIMEOUT, headers={"User-Agent": USER_AGENT}) as response:
            if response.status != 200:
                _LOGGER.debug("%s answered HTTP %s", url, response.status)
                return None
            text = await response.text(errors="replace")
    except (aiohttp.ClientError, asyncio.TimeoutError) as err:
        _LOGGER.debug("%s failed: %r", url, err)
        return None
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        _LOGGER.debug("%s did not return JSON", url)
        return None
    if not isinstance(data, dict) or not data.get("PumpName"):
        _LOGGER.debug("%s returned JSON without PumpName", url)
        return None
    return data


async def scan(session: aiohttp.ClientSession, hosts: list[str]) -> dict[str, Pump]:
    """Read every page from every host, one request at a time, keyed by PumpName.

    A host that does not answer the first page is skipped. Requests are not run
    in parallel: the pumps are small ESP8266 boards on a weak mesh.
    """
    pumps: dict[str, Pump] = {}
    for host in hosts:
        for page in PAGES:
            data = await fetch_page(session, host, page)
            if data is None:
                if page == PAGE_HOME:
                    break
                continue
            pump = pumps.setdefault(data["PumpName"], Pump(name=data["PumpName"]))
            pump.hosts.add(host)
            if page == PAGE_HOME:
                pump.home = data
                if data.get("MacAddress"):
                    pump.mac = data["MacAddress"].lower()
            elif page == PAGE_COUNTERS:
                pump.counters = data
            else:
                pump.alarms = data
    return pumps
