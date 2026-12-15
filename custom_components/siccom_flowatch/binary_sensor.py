"""Alarm states of the condensate pumps: anything other than "OK" is a problem."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import FlowatchConfigEntry
from .entity import FlowatchEntity, track_pumps

ALARMS = {
    "high_temperature_alarm_state": "TemperatureAlarmPumpState",
    "overheating_alarm_state": "OverHeatingAlarmPumpState",
    "high_level_alarm_state": "HeighLevelAlarmPumpState",
    "ice_alarm_state": "IceAlarmPumpState",
}


async def async_setup_entry(
    hass: HomeAssistant, entry: FlowatchConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    track_pumps(
        coordinator,
        lambda mac: async_add_entities(FlowatchAlarm(coordinator, mac, key) for key in ALARMS),
    )


class FlowatchAlarm(FlowatchEntity, BinarySensorEntity):
    def __init__(self, coordinator, mac: str, key: str) -> None:
        super().__init__(coordinator, mac, key)
        self.entity_description = BinarySensorEntityDescription(key=key, device_class=BinarySensorDeviceClass.PROBLEM)
        self.field = ALARMS[key]

    @property
    def is_on(self) -> bool | None:
        pump = self.pump
        if pump is None or self.field not in pump.alarms:
            return None
        return str(pump.alarms[self.field]).strip().upper() != "OK"
