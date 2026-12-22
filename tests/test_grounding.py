import unittest
from grounding import validate

class EvidenceTests(unittest.TestCase):
    lines = {"5": "    return price + discount", "8": "    return number % 2 == 1"}
    issue = dict(line=5, evidence="return number % 2 == 1", message="Parity reversed")

    def test_wrong_anchor(self):
        audit = []
        self.assertEqual(validate([self.issue], self.lines, audit)[0]["line"], 8)
        self.assertEqual(audit[0]["from"], 5)

    def test_duplicate(self):
        self.assertEqual(len(validate([self.issue]*2, self.lines)), 1)

    def test_ambiguous(self):
        self.assertFalse(validate([self.issue], {**self.lines, "12": self.lines["8"]}))

    def test_no_evidence(self):
        self.assertFalse(validate([dict(line=5, message="Parity reversed")], self.lines))

    def test_invented(self):
        self.assertFalse(validate([dict(self.issue, evidence="return True")], self.lines))
