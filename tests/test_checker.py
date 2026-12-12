import httpx
import pytest

from app.checker import Action, check_url, evaluate


@pytest.mark.parametrize(
    ("status", "failures", "ok", "expected"),
    [
        ("unknown", 0, True, ("up", 0, Action.NONE)),
        ("up", 0, False, ("up", 1, Action.NONE)),
        ("up", 1, False, ("up", 2, Action.NONE)),
        ("up", 2, False, ("down", 3, Action.OPEN_INCIDENT)),
        ("down", 3, False, ("down", 4, Action.NONE)),
        ("down", 7, True, ("up", 0, Action.CLOSE_INCIDENT)),
        ("unknown", 2, False, ("down", 3, Action.OPEN_INCIDENT)),
    ],
)
def test_evaluate(status, failures, ok, expected):
    tr = evaluate(status, failures, ok, threshold=3)
    assert (tr.status, tr.consecutive_failures, tr.action) == expected


def test_single_failure_after_recovery_does_not_reopen():
    tr = evaluate("down", 5, True, threshold=3)
    tr = evaluate(tr.status, tr.consecutive_failures, False, threshold=3)
    assert tr.action is Action.NONE


def _client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_check_url_ok():
    res = check_url(_client(lambda r: httpx.Response(204)), "http://x/")
    assert res.ok and res.status_code == 204 and res.error is None


def test_check_url_server_error():
    res = check_url(_client(lambda r: httpx.Response(500)), "http://x/")
    assert not res.ok and res.error == "HTTP 500"


def test_check_url_connection_error():
    def boom(request):
        raise httpx.ConnectError("refused", request=request)

    res = check_url(_client(boom), "http://x/")
    assert not res.ok and res.status_code is None and res.error == "ConnectError"
