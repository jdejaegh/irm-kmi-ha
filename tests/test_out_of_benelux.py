import json
from unittest.mock import AsyncMock

import pytest
from homeassistant.const import CONF_ZONE
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import issue_registry
from pytest_homeassistant.common import load_fixture
from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry

from custom_components.irm_kmi.coordinator import IrmKmiCoordinator
from custom_components.irm_kmi.data import ProcessedCoordinatorData
from custom_components.irm_kmi import OPTION_STYLE_STD
from custom_components.irm_kmi.const import (
    CONF_DARK_MODE,
    CONF_LANGUAGE_OVERRIDE,
    CONF_STYLE,
    CONF_USE_DEPRECATED_FORECAST,
    DOMAIN,
    OPTION_DEPRECATED_FORECAST_NOT_USED,
    REPAIR_OPT_DELETE,
    REPAIR_OPT_MOVE,
    REPAIR_SOLUTION,
)
from custom_components.irm_kmi.repairs import OutOfBeneluxRepairFlow
from custom_components.irm_kmi.sensor import IrmKmiNextSunMove
from custom_components.irm_kmi.weather import IrmKmiWeather


async def test_entities_work_with_empty_data(
        hass: HomeAssistant,
        mock_config_entry: MockConfigEntry,
        mock_config_entry_with_deprecated: MockConfigEntry,
) -> None:
    coordinator = IrmKmiCoordinator(hass, mock_config_entry)
    # This is what the coordinator returns when the zone is out of Benelux
    coordinator.data = ProcessedCoordinatorData()

    sunset = IrmKmiNextSunMove(coordinator, mock_config_entry, "sunset")
    assert sunset.native_value is None

    weather = IrmKmiWeather(coordinator, mock_config_entry)
    assert weather.get_forecasts_radar_service() == []

    weather = IrmKmiWeather(coordinator, mock_config_entry_with_deprecated)
    assert weather.extra_state_attributes == {"forecast": []}


async def test_one_repair_issue_per_config_entry(hass: HomeAssistant) -> None:
    forecast = json.loads(load_fixture("forecast_out_of_benelux.json"))

    for zone in ["zone.first", "zone.second"]:
        hass.states.async_set(
            zone,
            0,
            {"latitude": 50.738681639, "longitude": 4.054077148},
        )
        entry = MockConfigEntry(
            title=zone,
            domain=DOMAIN,
            data={
                CONF_ZONE: zone,
                CONF_STYLE: OPTION_STYLE_STD,
                CONF_DARK_MODE: True,
                CONF_USE_DEPRECATED_FORECAST: OPTION_DEPRECATED_FORECAST_NOT_USED,
                CONF_LANGUAGE_OVERRIDE: "none",
            },
            unique_id=zone,
        )
        entry.add_to_hass(hass)
        coordinator = IrmKmiCoordinator(hass, entry)
        coordinator._api.get_forecasts_coord = AsyncMock(return_value=dict(forecast))
        await coordinator._async_update_data()

    ir = issue_registry.async_get(hass)
    assert len([key for key in ir.issues if key[0] == DOMAIN]) == 2


@pytest.mark.parametrize("solution", [REPAIR_OPT_MOVE, REPAIR_OPT_DELETE])
async def test_repair_when_config_entry_is_already_deleted(
        hass: HomeAssistant,
        mock_irm_kmi_api_repair_in_benelux,
        solution: str,
) -> None:
    hass.states.async_set(
        "zone.home",
        0,
        {"latitude": 50.738681639, "longitude": 4.054077148},
    )
    repair_flow = OutOfBeneluxRepairFlow(
        {"config_entry_id": "deleted", "zone": "zone.home"}
    )
    repair_flow.hass = hass

    result = await repair_flow.async_step_confirm({REPAIR_SOLUTION: solution})

    assert result["type"] == FlowResultType.CREATE_ENTRY
