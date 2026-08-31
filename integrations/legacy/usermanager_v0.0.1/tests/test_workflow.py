import unittest

from usermanager.models import UserRecord
from usermanager.workflow import create_users, preflight


class FakeClient:
    def __init__(self):
        self.created = []

    def get_department_tree(self):
        return [
            {
                "title": "本单位(defaultDep)",
                "department": {"depId": 1, "depNameCN": "本单位", "depName": "defaultDep"},
                "children": [],
            }
        ]

    def get_roles(self):
        return [{"role": "CommonUser"}, {"role": "Security"}]

    def get_user_confs(self):
        return [{"userConf": "inner", "userConfCn": "一般"}]

    def get_user_groups(self):
        return []

    def check_user_name(self, login_name):
        return True, ""

    def check_user_card(self, card):
        return True, ""

    def check_user_password(self, password):
        return True, ""

    def create_user(self, payload):
        self.created.append(payload)
        return {"code": 0}


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.record = UserRecord(
            row_number=2,
            login_name="demo_user",
            display_name="示例用户",
            password="ExamplePassA1",
            department_path="本单位(defaultDep)",
            roles=("CommonUser", "Security"),
        )

    def test_preflight_then_create_sends_one_manual_add_request(self):
        client = FakeClient()
        checked = preflight(client, [self.record])
        self.assertEqual(checked[0].status, "success")
        self.assertEqual(checked.portal_snapshot["departments"][0]["dep_id"], 1)
        self.assertEqual(checked.portal_snapshot["roles"], [{"role": "CommonUser"}, {"role": "Security"}])

        results = create_users(client, checked)

        self.assertEqual(results[0].stage, "created")
        self.assertEqual(len(client.created), 1)
        payload = client.created[0]
        self.assertEqual(payload["userName"], "demo_user")
        self.assertEqual(payload["userDep"], 1)
        self.assertEqual(payload["userConf"], "inner")
        self.assertEqual(payload["userRole"], "CommonUser,Security")
        self.assertEqual(payload["userNoExpiration"], True)
        self.assertEqual(len(payload["userPassword"]), 344)
        self.assertNotEqual(payload["userPassword"], self.record.password)

    def test_failed_preflight_never_reaches_create(self):
        client = FakeClient()
        client.get_roles = lambda: [{"role": "CommonUser"}]
        checked = preflight(client, [self.record])

        results = create_users(client, checked)

        self.assertEqual(results[0].status, "failed")
        self.assertEqual(client.created, [])

    def test_existing_user_abort_policy_blocks_the_batch(self):
        client = FakeClient()
        client.check_user_name = lambda login_name: (False, "用户名已存在")

        checked = preflight(client, [self.record], existing_user_policy="abort")

        self.assertTrue(checked.blocked)
        self.assertEqual(checked.existing_users, ["demo_user"])
        self.assertEqual(checked[0].status, "failed")
        self.assertEqual(checked[0].stage, "existing")
        self.assertIn("终止整批", checked[0].message)
        self.assertEqual(create_users(client, checked), [checked[0]])
        self.assertEqual(client.created, [])

    def test_existing_user_skip_policy_allows_other_users(self):
        client = FakeClient()
        client.check_user_name = lambda login_name: (
            (False, "用户名已存在") if login_name == "demo_user" else (True, "")
        )
        new_record = UserRecord(
            row_number=3,
            login_name="new_user",
            display_name="新用户",
            password="ExamplePassA1",
            department_path="本单位(defaultDep)",
            roles=("CommonUser",),
        )

        checked = preflight(client, [self.record, new_record], existing_user_policy="skip")
        results = create_users(client, checked)

        self.assertFalse(checked.blocked)
        self.assertEqual([item.status for item in results], ["skipped", "success"])
        self.assertEqual([payload["userName"] for payload in client.created], ["new_user"])

    def test_replace_policy_requires_confirmation_and_still_blocks_until_endpoint_is_known(self):
        client = FakeClient()
        client.check_user_name = lambda login_name: (False, "用户名已存在")

        without_confirmation = preflight(client, [self.record], existing_user_policy="replace")
        with_confirmation = preflight(
            client,
            [self.record],
            existing_user_policy="replace",
            confirm_existing_delete=True,
        )

        self.assertTrue(without_confirmation.blocked)
        self.assertIn("confirm-existing-delete", without_confirmation[0].message)
        self.assertTrue(with_confirmation.blocked)
        self.assertIn("删除接口尚未确认", with_confirmation[0].message)

    def test_department_id_drift_blocks_without_confirmation(self):
        client = FakeClient()
        record = UserRecord(
            **{**self.record.__dict__, "department_id": 99}
        )

        checked = preflight(client, [record])

        self.assertTrue(checked.blocked)
        self.assertEqual(checked[0].status, "failed")
        self.assertIn("本地所属部门ID与门户不一致", checked[0].message)

    def test_department_id_drift_can_be_explicitly_confirmed(self):
        client = FakeClient()
        record = UserRecord(
            **{**self.record.__dict__, "department_id": 99}
        )

        checked = preflight(client, [record], allow_portal_drift=True)

        self.assertFalse(checked.blocked)
        self.assertEqual(checked[0].status, "success")
        self.assertEqual(checked[0].department_id, 1)
        self.assertEqual(len(checked.confirmed_drift), 1)

    def test_empty_user_conf_catalog_is_rejected_before_create(self):
        client = FakeClient()
        checked = preflight(client, [self.record], remote_user_confs=[])

        self.assertTrue(checked.blocked)
        self.assertTrue(any("门户未返回可用的默认用户配置" in blocker for blocker in checked.blockers))
        self.assertEqual(client.created, [])

    def test_unsynchronized_child_department_is_blocked_before_create(self):
        client = FakeClient()
        tree = [{
            "title": "本单位(defaultDep)",
            "department": {"depId": 1, "depNameCN": "本单位", "depName": "defaultDep"},
            "children": [{
                "title": "开发部(Dev)",
                "department": {
                    "depId": 2,
                    "depNameCN": "开发部",
                    "depName": "Dev",
                    "gidNumber": 0,
                    "depTId": 0,
                },
                "children": [],
            }],
        }]
        record = UserRecord(
            **{**self.record.__dict__, "department_path": "本单位(defaultDep)/开发部(Dev)", "department_id": 2}
        )

        checked = preflight(client, [record], remote_departments=tree)

        self.assertTrue(checked.blocked)
        self.assertEqual(client.created, [])
        self.assertIn("depTId=0", checked.blockers[0])
        self.assertIn("gidNumber=0", checked.blockers[0])


if __name__ == "__main__":
    unittest.main()
