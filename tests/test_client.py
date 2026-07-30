from unittest.mock import Mock, patch

import pytest

from ups_public_tracker import UPSClient, UPSTrackingError


def test_rejects_invalid_tracking_number() -> None:
    with pytest.raises(ValueError):
        UPSClient(minimum_interval_seconds=0).track("not-a-tracking-number")


@patch("ups_public_tracker.client.curl_requests.post")
def test_tracks_with_browser_issued_csrf(mock_post: Mock) -> None:
    mock_post.return_value.status_code = 200
    mock_post.return_value.json.return_value = {"trackDetails": [{"progressBarType": "Delivered"}]}
    client = UPSClient(minimum_interval_seconds=0)
    client._bootstrap = Mock(
        return_value=(
            [
                {"name": "X-CSRF-TOKEN", "value": "cookie"},
                {"name": "X-XSRF-TOKEN-ST", "value": "header"},
            ],
            "https://www.ups.com/track?loc=en_US&tracknum=1Z999AA10123456784",
        )
    )

    result = client.track("1Z999AA10123456784")

    assert result.status == "Delivered"
    assert mock_post.call_args.kwargs["headers"]["x-xsrf-token"] == "header"
    assert mock_post.call_args.kwargs["cookies"] == {"X-CSRF-TOKEN": "cookie"}


def test_fails_without_csrf_state() -> None:
    client = UPSClient(minimum_interval_seconds=0)
    client._bootstrap = Mock(return_value=([], "https://www.ups.com/track"))
    with pytest.raises(UPSTrackingError, match="CSRF"):
        client.track("1Z999AA10123456784")
