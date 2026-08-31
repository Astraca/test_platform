import unittest

from usermanager.departments import resolve_department
from usermanager.errors import DepartmentResolutionError


class DepartmentTests(unittest.TestCase):
    def setUp(self):
        self.tree = [
            {
                "title": "本单位(defaultDep)",
                "department": {"depId": 1, "depNameCN": "本单位", "depName": "defaultDep"},
                "children": [
                    {
                        "title": "后勤部(TT)",
                        "department": {"depId": 4, "depNameCN": "后勤部", "depName": "TT"},
                        "children": [],
                    },
                    {
                        "title": "研发部(dev)",
                        "department": {"depId": 2, "depNameCN": "研发部", "depName": "dev"},
                        "children": [
                            {
                                "title": "质量部(QA)",
                                "department": {"depId": 3, "depNameCN": "质量部", "depName": "QA"},
                                "children": [],
                            }
                        ],
                    }
                ],
            }
        ]

    def test_resolve_nested_path(self):
        self.assertEqual(resolve_department(self.tree, "本单位(defaultDep)/研发部(dev)"), 2)

    def test_resolve_three_level_path(self):
        self.assertEqual(resolve_department(self.tree, "本单位(defaultDep)/研发部(dev)/质量部(QA)"), 3)

    def test_incomplete_or_empty_path_segments_fail(self):
        for path in (
            "本单位(defaultDep)/研发部",
            "本单位(defaultDep)/研发部(dev)/",
            "本单位(defaultDep)//研发部(dev)",
        ):
            with self.subTest(path=path):
                with self.assertRaises(DepartmentResolutionError):
                    resolve_department(self.tree, path)

    def test_ambiguous_or_missing_path_fails(self):
        with self.assertRaises(DepartmentResolutionError):
            resolve_department(self.tree, "未知(dep)")


if __name__ == "__main__":
    unittest.main()
