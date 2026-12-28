import unittest, sys

sys.path.insert(0, "code")
from worker import *


class Rules(unittest.TestCase):
    def setUp(self):
        self.r, self.v = tokenize(case)

    def test_clean(self):
        validate(self.r, REGION, MODEL)
        for val in self.v.values():
            self.assertNotIn(val, json.dumps(self.r))

    def test_deny(self):
        for row in [
            case,
            {**self.r, "notes": "x"},
            {**self.r, "income": True},
            {**self.r, "cpf": case["cpf"]},
        ]:
            with self.assertRaises(ValueError):
                validate(row, REGION, MODEL)

    def test_scope(self):
        for r, m in [("us-west-2", MODEL), (REGION, "amazon.nova-lite-v1:0")]:
            with self.assertRaises(ValueError):
                validate(self.r, r, m)

    def test_output(self):
        self.assertEqual(restore("[PERSON_001]", self.v), case["name"])
        for text in [
            "x",
            "[ACCOUNT_001]",
            "[PERSON_001] [DOCUMENT_001]",
            "[PERSON_001]" * 2,
        ]:
            with self.assertRaises(ValueError):
                restore(text, self.v)


if __name__ == "__main__":
    unittest.main()
