import unittest
from unittest.mock import patch

from usermanager.cli import ACTIONS, _parser, _unknown_department_policy
from usermanager.models import UserRecord


class FakeConsole:
    def __init__(self, choice="1"):
        self.choice = choice
        self.messages = []
        self.prompts = []

    def print(self, message):
        self.messages.append(message)

    def input(self, prompt):
        self.prompts.append(prompt)
        return self.choice


class CliTests(unittest.TestCase):
    def test_only_supported_actions_are_exposed(self):
        self.assertEqual(ACTIONS, ("validate", "preflight", "all"))
        with self.assertRaises(SystemExit):
            _parser().parse_args(["create"])

    def test_input_and_configuration_defaults_are_fixed(self):
        args = _parser().parse_args(["validate"])
        self.assertEqual(args.input, "input/user.csv")
        self.assertEqual(args.existing_user, "skip")
        self.assertFalse(hasattr(args, "config"))
        self.assertFalse(hasattr(args, "role_catalog"))
        self.assertFalse(hasattr(args, "report_dir"))

    def test_preflight_only_warns_for_unknown_department(self):
        console = FakeConsole()
        record = UserRecord(2, "demo", "示例", "ExamplePassA1", department_id=999)

        with patch("usermanager.cli.sys.stdin") as stdin:
            stdin.isatty.return_value = True
            policy = _unknown_department_policy([record], console, "preflight")

        self.assertEqual(policy, "skip")
        self.assertEqual(console.prompts, [])
        self.assertIn("预检", "".join(console.messages))

    def test_all_uses_zero_to_abort_and_one_to_continue(self):
        record = UserRecord(2, "demo", "示例", "ExamplePassA1", department_id=999)

        with patch("usermanager.cli.sys.stdin") as stdin:
            stdin.isatty.return_value = True
            continue_console = FakeConsole("1")
            self.assertEqual(_unknown_department_policy([record], continue_console, "all"), "skip")
            self.assertIn("0 终止整批，1 继续", continue_console.prompts[0])

            abort_console = FakeConsole("0")
            self.assertEqual(_unknown_department_policy([record], abort_console, "all"), "abort")


if __name__ == "__main__":
    unittest.main()
