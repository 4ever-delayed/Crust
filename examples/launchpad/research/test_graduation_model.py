import unittest
from graduation_model import Snapshot, Status, mock_transition

class Tests(unittest.TestCase):
    def test_example(self):
        self.assertEqual(mock_transition(Snapshot(Status.PENDING, 100, 50, 5),
                                         Snapshot(Status.COMPLETE, 0, 5, 5, 100, 45)), "consistent")
    def test_still_pending(self):
        s = Snapshot(Status.PENDING, 100, 50, 5)
        self.assertEqual(mock_transition(s, s), "review")
    def test_missing_funds(self):
        self.assertEqual(mock_transition(Snapshot(Status.PENDING, 100, 50, 5),
                                         Snapshot(Status.COMPLETE, 0, 5, 5, 100, 44)), "review")
    def test_bad_input(self):
        self.assertEqual(mock_transition(Snapshot(Status.PENDING, 100, 50, 5),
                                         Snapshot(Status.COMPLETE, 0, 4, 5, 100, 46)), "invalid")
    def test_reserved_fee_disagreement(self):
        self.assertEqual(mock_transition(Snapshot(Status.PENDING, 100, 50, 5),
                                         Snapshot(Status.COMPLETE, 0, 5, 4, 100, 45)), "review")

if __name__ == "__main__":
    unittest.main()
