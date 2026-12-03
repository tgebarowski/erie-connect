"""Expired-token handling: sign in again and retry once."""
import unittest
from unittest import mock

from requests import HTTPError, RequestException, Response

from erie_connect.client import ErieConnect

LOGIN_HEADERS = {"Access-Token": "fresh", "Client": "c", "Uid": "u", "Expiry": "9999999999"}


def _response(status, body=b"{}", headers=None):
    r = Response()
    r.status_code = status
    r._content = body
    r.url = "https://example.test"
    r.headers.update(headers or {})
    return r


def _client():
    client = ErieConnect("user", "pass",
                         ErieConnect.Auth("expired", "c", "u", 0),
                         ErieConnect.Device(1, "softener"))
    client._session = mock.MagicMock()
    return client


class ReauthTestCase(unittest.TestCase):

    def test_expired_token_signs_in_again_and_returns_data(self):
        client = _client()
        client._session.get.side_effect = [_response(401), _response(200, b'{"total_volume": "10 L"}')]
        client._session.post.return_value = _response(200, headers=LOGIN_HEADERS)

        response = client.info()

        self.assertEqual(response.content, {"total_volume": "10 L"})
        self.assertEqual(client.auth.access_token, "fresh")
        self.assertEqual(client._session.post.call_count, 1)
        retry_headers = client._session.get.call_args_list[1].kwargs["headers"]
        self.assertEqual(retry_headers["Access-Token"], "fresh")

    def test_still_unauthorized_after_sign_in_raises(self):
        client = _client()
        client._session.get.return_value = _response(401)
        client._session.post.return_value = _response(200, headers=LOGIN_HEADERS)

        with self.assertRaises(HTTPError):
            client.info()
        self.assertEqual(client._session.get.call_count, 2)

    def test_wrong_password_raises_without_looping(self):
        client = _client()
        client._session.get.return_value = _response(401)
        client._session.post.return_value = _response(401)

        with self.assertRaises(HTTPError):
            client.info()
        self.assertEqual(client._session.post.call_count, 1)

    def test_server_error_raises(self):
        client = _client()
        client._session.get.return_value = _response(500)

        with self.assertRaises(RequestException):
            client.info()
        client._session.post.assert_not_called()

    def test_debug_output_is_off_by_default(self):
        client = _client()
        client._session.get.return_value = _response(200)
        with mock.patch("builtins.print") as printed:
            client.info()
        printed.assert_not_called()


if __name__ == "__main__":
    unittest.main()
