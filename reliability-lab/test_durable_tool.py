import concurrent.futures
import tempfile
import unittest
from pathlib import Path

from durable_tool import Conflict, experiment, init, reserve, state


class DurableToolTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "test.db"
        init(self.path)

    def test_actual_process_crash_before_and_after_commit(self):
        result = experiment()["cases"]
        self.assertEqual(result["before_commit"]["after_interruption"]["effects"], 0)
        self.assertEqual(result["after_commit"]["after_interruption"]["effects"], 1)
        for case in result.values():
            self.assertEqual(case["final"], {"stock": 8, "effects": 1, "receipts": 1})

    def test_same_identity_replays_original_receipt(self):
        a = reserve(self.path, "tenant-a", "op", 2)
        reserve(self.path, "tenant-a", "other", 1)
        self.assertEqual(reserve(self.path, "tenant-a", "op", 2), a)
        self.assertEqual(state(self.path), {"stock": 7, "effects": 2, "receipts": 2})

    def test_different_arguments_conflict(self):
        reserve(self.path, "tenant-a", "op", 2)
        with self.assertRaises(Conflict):
            reserve(self.path, "tenant-a", "op", 3)
        self.assertEqual(state(self.path), {"stock": 8, "effects": 1, "receipts": 1})

    def test_scopes_do_not_deduplicate_each_other(self):
        reserve(self.path, "tenant-a", "op", 2)
        reserve(self.path, "tenant-b", "op", 2)
        self.assertEqual(state(self.path), {"stock": 6, "effects": 2, "receipts": 2})

    def test_concurrent_retries_commit_once(self):
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            receipts = list(pool.map(lambda _: reserve(self.path, "tenant-a", "op", 2), range(16)))
        self.assertTrue(all(x == receipts[0] for x in receipts))
        self.assertEqual(state(self.path), {"stock": 8, "effects": 1, "receipts": 1})

    def test_terminal_insufficient_stock_cached(self):
        reserve(self.path, "tenant-a", "op", 9)
        a = reserve(self.path, "tenant-a", "other", 2)
        self.assertEqual(a["reserved"], 0)
        self.assertEqual(reserve(self.path, "tenant-a", "other", 2), a)
        self.assertEqual(state(self.path), {"stock": 1, "effects": 1, "receipts": 2})

    def test_invalid_arguments_no_mutation(self):
        for qty in (True, -1, 0, 11, 1.0):
            with self.assertRaises(ValueError):
                reserve(self.path, "tenant-a", "op", qty)
        self.assertEqual(state(self.path), {"stock": 10, "effects": 0, "receipts": 0})


if __name__ == "__main__":
    unittest.main()
