from contextlib import contextmanager
from unittest.mock import patch


@contextmanager
def mock_do_request(env, response):
    """Patch google.service._do_request to return a canned (status, payload, date) tuple."""
    def _fake(self, uri, params=None, headers=None, method="GET", **kw):
        return (200, response, None)
    with patch.object(type(env["google.service"]), "_do_request", _fake):
        yield
