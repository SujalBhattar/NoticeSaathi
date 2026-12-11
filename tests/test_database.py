import tempfile
import unittest
from pathlib import Path

from utils import database


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_path = database.DB_PATH
        database.DB_PATH = Path(self.temp_dir.name) / "test.db"
        database.init_db()

    def tearDown(self):
        database.DB_PATH = self.original_path
        self.temp_dir.cleanup()

    def test_notice_and_task_lifecycle(self):
        notice_id = database.save_notice("abc123", "notice.pdf", "[Page 1] Apply by 01/02/2027", 1)
        self.assertEqual(len(database.list_notices()), 1)

        task_id = database.add_task(notice_id, "Submit application", "2027-02-01", "Page 1")
        tasks = database.list_tasks(notice_id)
        self.assertEqual(len(tasks), 1)
        self.assertEqual(tasks[0]["title"], "Submit application")
        self.assertEqual(tasks[0]["due_date"], "2027-02-01")

        database.set_task_completed(task_id, True)
        self.assertEqual(database.list_tasks(notice_id)[0]["completed"], 1)
        self.assertEqual(database.list_all_tasks()[0]["filename"], "notice.pdf")

        database.delete_task(task_id)
        self.assertEqual(database.list_tasks(notice_id), [])


if __name__ == "__main__":
    unittest.main()
