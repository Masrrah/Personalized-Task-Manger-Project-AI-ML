import datetime as dt
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import database
import scheduler
from ml_predict import predict_task
from task_splitting import calculate_split_chunks


class CoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.patcher = patch.object(database, "DB_PATH", Path(self.temp.name) / "test.db")
        self.patcher.start()
        self.addCleanup(self.patcher.stop)
        database.init_db()

    def test_fresh_database(self):
        database.init_db()
        self.assertEqual(database.get_tasks(), [])
        self.assertEqual(database.get_mood_statistics()["completion_rate"], 0)
        self.assertIsNone(database.get_mood_statistics()["avg_mood"])
        self.assertEqual(database.get_user_settings()["work_start_time"], "09:00")

    def test_task_persistence(self):
        task_id = database.add_task("Read chapter", "", "study", 3, 4,
                                    "2030-01-05", "23:59", 60, "Medium")
        self.assertEqual(database.get_task_by_id(task_id)["title"], "Read chapter")

    def test_prediction(self):
        result = predict_task("Study for exam", "study", 4, 5, 3)
        self.assertAlmostEqual(result["predicted_duration"], 117.19182822442325, places=5)
        self.assertEqual(result["predicted_priority"], "High")

    def test_splitting(self):
        chunks = calculate_split_chunks(120)
        self.assertEqual(sum(chunks), 120)
        self.assertTrue(all(25 <= x <= 45 for x in chunks))
        self.assertEqual(calculate_split_chunks(90), [])

    def test_free_slots_respect_commitments(self):
        date = "2030-01-02"
        settings = database.get_user_settings()
        database.add_fixed_block("class", "Example class", day_of_week=None, start_time="10:00", end_time="11:00",
                                 specific_date=date, recurring=False)
        free = scheduler.get_free_slots(date, settings)
        self.assertTrue(free)
        self.assertTrue(all(s["end_min"] <= 600 or s["start_min"] >= 660 for s in free))

    def test_wellbeing_score(self):
        settings = database.get_user_settings()
        slot = {"start_min": 600, "end_min": 660}
        hard = {"difficulty": 5, "priority": "Medium"}
        low = scheduler.score_time_slot(slot, hard, "2030-01-02", settings,
                                        {"mood_score": 2, "energy_level": 1})
        high = scheduler.score_time_slot(slot, hard, "2030-01-02", settings,
                                         {"mood_score": 5, "energy_level": 5})
        self.assertGreater(high, low)


if __name__ == "__main__":
    unittest.main()
