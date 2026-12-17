"""Initial-render smoke tests; these do not verify every interaction or visual detail."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
import database

ROOT = Path(__file__).resolve().parents[1]


class PageTests(unittest.TestCase):
    def test_initial_pages(self):
        with tempfile.TemporaryDirectory() as d:
            with patch.object(database, "DB_PATH", Path(d) / "test.db"):
                for name in ["Home.py", "pages/1_Mood_Tracker.py",
                             "pages/2_Fixed_Blocks.py", "pages/3_Weekly_Schedule.py"]:
                    with self.subTest(page=name):
                        page = AppTest.from_file(str(ROOT / name), default_timeout=45).run()
                        self.assertFalse(page.exception, str(page.exception))


if __name__ == "__main__":
    unittest.main()
