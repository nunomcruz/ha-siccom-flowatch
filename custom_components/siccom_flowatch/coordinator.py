"""Polling coordinator for SICCOM mini Flowatch 3 pumps."""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import Pump, parse_hosts, scan
from .const import CONF_HOSTS, DOMAIN, SCAN_INTERVAL

_LOGGER = logging.getLogger(__name__)

# The pumps sometimes report 0 °C for a temperature they did not read.
TEMPERATURE_FIELDS = ("PumpTemperature", "WaterTemperature")

type FlowatchConfigEntry = ConfigEntry[FlowatchCoordinator]


class FlowatchCoordinator(DataUpdateCoordinator[dict[str, Pump]]):
    """Scan the configured addresses and key the pumps by MAC address."""

    def __init__(self, hass: HomeAssistant, entry: FlowatchConfigEntry) -> None:
        super().__init__(hass, _LOGGER, config_entry=entry, name=DOMAIN, update_interval=SCAN_INTERVAL)
        self.hosts = parse_hosts(entry.options.get(CONF_HOSTS, entry.data[CONF_HOSTS]))
        self.session = async_get_clientsession(hass)

    async def _async_update_data(self) -> dict[str, Pump]:
        by_name = await scan(self.session, self.hosts)
        if not by_name:
            raise UpdateFailed(f"no pump answered on {len(self.hosts)} addresses")
        previous = self.data or {}
        pumps: dict[str, Pump] = {}
        for pump in by_name.values():
            if pump.mac is None:
                _LOGGER.debug("%s seen without its home page, skipped this round", pump.name)
                continue
            old = previous.get(pump.mac)
            for key in TEMPERATURE_FIELDS:
                if str(pump.home.get(key)) == "0" and old is not None:
                    pump.home[key] = old.home.get(key)
            if not pump.counters and old is not None:
                pump.counters = old.counters
            if not pump.alarms and old is not None:
                pump.alarms = old.alarms
            pumps[pump.mac] = pump
        missing = set(previous) - set(pumps)
        if missing:
            _LOGGER.info("Pumps not seen this round: %s", ", ".join(previous[mac].name for mac in missing))
        return pumps
