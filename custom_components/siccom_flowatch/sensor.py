"""Sensors of the condensate pumps."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import EntityCategory, UnitOfTemperature, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api import Pump
from .coordinator import FlowatchConfigEntry
from .entity import FlowatchEntity, track_pumps


def to_int(value: Any) -> int | None:
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return None


def to_timestamp(value: Any) -> datetime | None:
    seconds = to_int(value)
    if not seconds:
        return None
    return datetime.fromtimestamp(seconds, tz=timezone.utc)


@dataclass(frozen=True, kw_only=True)
class FlowatchSensorDescription(SensorEntityDescription):
    value_fn: Callable[[Pump], Any]


def temperature(key: str, field: str, category: EntityCategory | None = None) -> FlowatchSensorDescription:
    return FlowatchSensorDescription(
        key=key,
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=category,
        value_fn=lambda pump: to_int((pump.home | pump.alarms).get(field)),
    )


def alarm_count(key: str, field: str) -> FlowatchSensorDescription:
    return FlowatchSensorDescription(
        key=key,
        state_class=SensorStateClass.TOTAL,
        value_fn=lambda pump: to_int(pump.alarms.get(field)),
    )


SENSORS: tuple[FlowatchSensorDescription, ...] = (
    FlowatchSensorDescription(
        key="cycles",
        icon="mdi:pump",
        state_class=SensorStateClass.TOTAL_INCREASING,
        value_fn=lambda pump: to_int(pump.counters.get("CntPumpCycle")),
    ),
    FlowatchSensorDescription(
        key="running_hours",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.HOURS,
        state_class=SensorStateClass.TOTAL_INCREASING,
        value_fn=lambda pump: to_int(pump.counters.get("CntHoursPumpLifeTime")),
    ),
    temperature("pump_temperature", "PumpTemperature"),
    temperature("water_temperature", "WaterTemperature"),
    alarm_count("high_temperature_alarms", "CntAlHighTemp"),
    alarm_count("overheating_alarms", "CntAlOverHeat"),
    alarm_count("ice_alarms", "CntAlIceTemp"),
    alarm_count("high_level_alarms", "CntAlWaterLevel"),
    temperature("high_temperature_alarm_threshold", "HighTemperatureAlarmThreshold", EntityCategory.DIAGNOSTIC),
    temperature("overheat_temperature_alarm_threshold", "OverheatTemperatureAlarmThreshold", EntityCategory.DIAGNOSTIC),
    temperature("ice_temperature_alarm_threshold", "IceTemperatureAlarmThreshold", EntityCategory.DIAGNOSTIC),
    FlowatchSensorDescription(
        key="last_maintenance",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=lambda pump: to_timestamp(pump.home.get("LastMaintenance")),
    ),
    FlowatchSensorDescription(
        key="first_service_date",
        device_class=SensorDeviceClass.TIMESTAMP,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda pump: to_timestamp(pump.home.get("FirstServiceDate")),
    ),
    FlowatchSensorDescription(
        key="firmware_version",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda pump: pump.home.get("FirmwareVersion"),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: FlowatchConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    track_pumps(
        coordinator,
        lambda mac: async_add_entities(FlowatchSensor(coordinator, mac, description) for description in SENSORS),
    )


class FlowatchSensor(FlowatchEntity, SensorEntity):
    entity_description: FlowatchSensorDescription

    def __init__(self, coordinator, mac: str, description: FlowatchSensorDescription) -> None:
        super().__init__(coordinator, mac, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> Any:
        pump = self.pump
        return None if pump is None else self.entity_description.value_fn(pump)
