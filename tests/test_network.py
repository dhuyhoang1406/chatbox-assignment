from unittest.mock import Mock

import httpx
import pytest

from src.orbit import network


def test_retry_reads(monkeypatch):
    wait = Mock()
    monkeypatch.setattr(network.time, "sleep", wait)
    send = Mock(
        side_effect=[
            httpx.ReadTimeout("timeout"),
            httpx.Response(503),
            httpx.Response(200),
        ]
    )
    assert network.request(send, "GET", "https://example.org").status_code == 200
    assert [c.args[0] for c in wait.call_args_list] == [1, 2]


@pytest.mark.parametrize(
    "method,status", [("POST", 503), ("DELETE", 502), ("GET", 429), ("GET", 401)]
)
def test_no_replay(method, status):
    send = Mock(return_value=httpx.Response(status))
    assert network.request(send, method, "https://example.org").status_code == status
    send.assert_called_once()
