import unittest

from usermanager.client import PortalClient
from usermanager.config import PortalConfig
from usermanager.errors import PortalError


class FakeResponse:
    def __init__(self, body=b'{"code": 0}', status=200):
        self.body = body
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def read(self):
        return self.body

    def getcode(self):
        return self.status


class CaptureOpener:
    def __init__(self, body=b'{"code": 0}'):
        self.request = None
        self.body = body

    def open(self, request, timeout):
        self.request = request
        return FakeResponse(self.body)


class ClientRequestTests(unittest.TestCase):
    def test_connectivity_checks_management_entry(self):
        config = PortalConfig("https://172.28.32.60", "hfeng", "not-used", insecure=True)
        client = PortalClient(config)
        opener = CaptureOpener()
        client.opener = opener

        client.check_connectivity()

        self.assertEqual(opener.request.full_url, "https://172.28.32.60/sysadmin/")
        self.assertEqual(opener.request.get_method(), "GET")

    def test_connectivity_rejects_http_error_status(self):
        config = PortalConfig("https://172.28.32.60", "hfeng", "not-used", insecure=True)
        client = PortalClient(config)
        client.opener = type(
            "Opener",
            (),
            {"open": lambda self, request, timeout: FakeResponse(status=503)},
        )()

        with self.assertRaisesRegex(PortalError, "门户地址不可访问: HTTP 503"):
            client.check_connectivity()

    def test_request_uses_browser_headers_and_form_encoding(self):
        config = PortalConfig("https://172.28.32.60", "hfeng", "not-used", insecure=True)
        client = PortalClient(config)
        opener = CaptureOpener()
        client.opener = opener

        response = client._request(
            "https://172.28.32.60/sysadmin/userMgt/checkUserName",
            "POST",
            {"userName": "demo_user", "originalUserName": ""},
            "application/x-www-form-urlencoded",
        )

        self.assertEqual(response, {"code": 0})
        self.assertEqual(opener.request.get_header("Origin"), "https://172.28.32.60")
        self.assertEqual(opener.request.get_header("X-requested-with"), "XMLHttpRequest")
        self.assertEqual(opener.request.get_header("Content-type"), "application/x-www-form-urlencoded; charset=UTF-8")
        self.assertIn(b"userName=demo_user", opener.request.data)

    def test_non_object_response_is_rejected(self):
        config = PortalConfig("https://172.28.32.60", "hfeng", "not-used", insecure=True)
        client = PortalClient(config)
        client.opener = type("Opener", (), {"open": lambda self, request, timeout: FakeResponse(b"[]")})()

        with self.assertRaisesRegex(PortalError, "服务端返回结构不是对象"):
            client.get_roles()

    def test_get_user_confs_uses_form_post(self):
        config = PortalConfig("https://172.28.32.60", "hfeng", "not-used", insecure=True)
        client = PortalClient(config)
        opener = CaptureOpener(b'{"code":0,"data":[{"userConf":"inner"}]}')
        client.opener = opener

        self.assertEqual(client.get_user_confs(), [{"userConf": "inner"}])
        self.assertEqual(opener.request.full_url, "https://172.28.32.60/sysadmin/userConf/getAllUserConf")
        self.assertEqual(opener.request.get_method(), "POST")
        self.assertEqual(
            opener.request.get_header("Content-type"),
            "application/x-www-form-urlencoded; charset=UTF-8",
        )

    def test_get_user_groups_reads_items_from_response(self):
        config = PortalConfig("https://172.28.32.60", "hfeng", "not-used", insecure=True)
        client = PortalClient(config)
        opener = CaptureOpener(b'{"code":0,"data":{"items":[{"group_name":"Dev"}]}}')
        client.opener = opener

        self.assertEqual(client.get_user_groups(), [{"group_name": "Dev"}])
        self.assertEqual(opener.request.full_url, "https://172.28.32.60/sysadmin/config/usergroup/list")
        self.assertEqual(opener.request.get_method(), "GET")


if __name__ == "__main__":
    unittest.main()
