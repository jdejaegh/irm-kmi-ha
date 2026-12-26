import copy
from datetime import datetime

from freezegun import freeze_time
from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry

from custom_components.irm_kmi.binary_sensor import IrmKmiWarning
from custom_components.irm_kmi.coordinator import IrmKmiCoordinator
from custom_components.irm_kmi.weather import IrmKmiWeather
from tests.conftest import get_api_data


@freeze_time(datetime.fromisoformat("2024-01-21T14:15:00+01:00"))
async def test_daily_forecast_does_not_change_twice_daily_forecast(
        hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    coordinator = IrmKmiCoordinator(hass, mock_config_entry)
    coordinator._api._api_data = get_api_data("high_low_temp.json")
    coordinator.data = await coordinator.process_api_data()
    weather = IrmKmiWeather(coordinator, mock_config_entry)

    before = copy.deepcopy(await weather.async_forecast_twice_daily())
    await weather.async_forecast_daily()
    after = await weather.async_forecast_twice_daily()

    assert before == after


@freeze_time(datetime.fromisoformat("2024-01-12T07:55:00+01:00"))
async def test_warning_attributes_do_not_change_coordinator_data(
        hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    coordinator = IrmKmiCoordinator(hass, mock_config_entry)
    coordinator._api._api_data = get_api_data("be_forecast_warning.json")
    coordinator.data = await coordinator.process_api_data()
    before = copy.deepcopy(coordinator.data["warnings"])
    assert len(before) > 0

    attrs = IrmKmiWarning(coordinator, mock_config_entry).extra_state_attributes

    assert attrs["warnings"][0]["is_active"]
    assert coordinator.data["warnings"] == before
