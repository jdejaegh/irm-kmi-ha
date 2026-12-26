import asyncio
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry

from custom_components.irm_kmi.camera import IrmKmiRadar
from custom_components.irm_kmi.coordinator import IrmKmiCoordinator
from custom_components.irm_kmi.data import ProcessedCoordinatorData
from custom_components.irm_kmi.irm_kmi_api.data import (
    AnimationFrameData,
    RadarAnimationData,
)
from custom_components.irm_kmi.irm_kmi_api.rain_graph import RainGraph


class FakeImageApi:
    """Returns the URL as image content so that frames can be identified"""

    async def get_image(self, url):
        await asyncio.sleep(0.01)
        return url.encode()


async def get_rain_graph_with_images_to_download() -> RainGraph:
    start = datetime(2023, 12, 26, 18, 30, tzinfo=timezone.utc)
    data = RadarAnimationData(
        sequence=[
            AnimationFrameData(
                time=start + timedelta(minutes=10 * i),
                image=f"frame{i}",
                value=0,
                position=0,
                position_lower=0,
                position_higher=0,
            )
            for i in range(6)
        ],
        most_recent_image_idx=2,
        hint="Testing SVG camera",
        unit="mm/10min",
        location="location",
    )
    return await RainGraph(
        data,
        country="BE",
        style="standard_style",
        tz=timezone.utc,
        api_client=FakeImageApi(),
    ).build()


async def test_still_and_animated_requested_at_the_same_time() -> None:
    reference = await get_rain_graph_with_images_to_download()
    still_reference = await reference.get_still()
    animated_reference = await reference.get_animated()

    rain_graph = await get_rain_graph_with_images_to_download()
    still, animated = await asyncio.gather(
        rain_graph.get_still(), rain_graph.get_animated()
    )

    assert still == still_reference
    assert animated == animated_reference


async def test_frames_stay_in_order_when_downloaded_at_the_same_time() -> None:
    rain_graph = await get_rain_graph_with_images_to_download()

    await asyncio.gather(rain_graph.get_still(), rain_graph.get_animated())

    images = [f["image"] for f in rain_graph._animation_data["sequence"]]
    assert images == [f"frame{i}".encode() for i in range(6)]


async def test_two_camera_streams_do_not_share_state(
        hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    coordinator = IrmKmiCoordinator(hass, mock_config_entry)
    animation = MagicMock()
    animation.get_animated = AsyncMock(return_value=b"<svg/>")
    coordinator.data = ProcessedCoordinatorData(animation=animation)
    camera = IrmKmiRadar(coordinator, mock_config_entry)
    image_callbacks = []

    async def fake_stream(request, image_cb, content_type, interval):
        image_callbacks.append(image_cb)

    with patch(
            "custom_components.irm_kmi.camera.async_get_still_stream", fake_stream
    ):
        await camera.handle_async_mjpeg_stream(MagicMock())
        assert await image_callbacks[0]() == b"<svg/>"

        # A second viewer opens the stream before the first one is done
        await camera.handle_async_mjpeg_stream(MagicMock())
        assert await image_callbacks[0]() is None
        assert await image_callbacks[1]() == b"<svg/>"
        assert await image_callbacks[1]() is None
