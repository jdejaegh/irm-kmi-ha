from datetime import timedelta
from unittest.mock import AsyncMock, MagicMock

from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry

from custom_components.irm_kmi.coordinator import IrmKmiCoordinator
from custom_components.irm_kmi.data import ProcessedCoordinatorData
from custom_components.irm_kmi.irm_kmi_api.api import IrmKmiApiError


async def test_old_data_expires_when_api_keeps_failing(
        hass: HomeAssistant, mock_config_entry: MockConfigEntry, freezer
) -> None:
    hass.states.async_set(
        "zone.home",
        0,
        {"latitude": 50.738681639, "longitude": 4.054077148},
    )
    mock_config_entry.add_to_hass(hass)
    coordinator = IrmKmiCoordinator(hass, mock_config_entry)
    coordinator._api.refresh_forecasts_coord = AsyncMock()
    coordinator._api.get_city = MagicMock(return_value="Brussels")
    coordinator.process_api_data = AsyncMock(return_value=ProcessedCoordinatorData())

    await coordinator.async_refresh()
    assert coordinator.last_update_success

    coordinator._api.refresh_forecasts_coord = AsyncMock(side_effect=IrmKmiApiError)

    # Old data is kept for a short while
    freezer.tick(timedelta(minutes=7))
    await coordinator.async_refresh()
    assert coordinator.last_update_success

    # But not forever
    for _ in range(9):
        freezer.tick(timedelta(minutes=7))
        await coordinator.async_refresh()
    assert not coordinator.last_update_success
