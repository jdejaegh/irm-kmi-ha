from datetime import datetime
from unittest.mock import AsyncMock, MagicMock
from zoneinfo import ZoneInfo

import pytest
from freezegun import freeze_time

from custom_components.irm_kmi.irm_kmi_api.api import IrmKmiApiClient
from tests.conftest import get_api_with_data

TZ = ZoneInfo("Europe/Brussels")


@pytest.mark.parametrize("missing_key", ["uri", "time"])
def test_incomplete_radar_frames_are_skipped(missing_key: str) -> None:
    api = get_api_with_data("forecast.json")
    frames = api._api_data["animation"]["sequence"]
    frame_count = len(frames)
    frames[3][missing_key] = None

    result = api.get_animation_data(TZ, "en", "standard_style", False)

    assert len(result["sequence"]) == frame_count - 1


@freeze_time(datetime.fromisoformat("2023-12-27T12:00:00+01:00"))
def test_most_recent_frame_is_the_last_one_when_all_frames_are_in_the_past() -> None:
    api = get_api_with_data("forecast.json")

    result = api.get_animation_data(TZ, "en", "standard_style", False)

    assert result["most_recent_image_idx"] == len(result["sequence"]) - 1


async def test_etag_is_not_reused_for_another_location() -> None:
    IrmKmiApiClient._cache.clear()
    sent_headers = []

    async def request(method, url, headers, json, params):
        sent_headers.append(dict(headers))
        response = MagicMock(status=200, headers={"ETag": f"etag-{params['lat']}"})
        response.read = AsyncMock(return_value=b"{}")
        return response

    session = MagicMock()
    session.request = request
    api = IrmKmiApiClient(session=session, user_agent="test")

    try:
        await api.get_forecasts_coord({"lat": 50.0, "long": 4.0})
        await api.get_forecasts_coord({"lat": 51.0, "long": 5.0})
        await api.get_forecasts_coord({"lat": 50.0, "long": 4.0})
    finally:
        IrmKmiApiClient._cache.clear()

    assert "If-None-Match" not in sent_headers[0]
    assert "If-None-Match" not in sent_headers[1]
    assert sent_headers[2]["If-None-Match"] == "etag-50.0"
