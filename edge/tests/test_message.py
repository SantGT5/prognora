import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
import main  # noqa: E402


class BuildMessageTest(unittest.TestCase):
    def test_only_allowed_fields_are_sent(self):
        msg = main.build_message(
            structure_id="s-1",
            seq=1,
            ts=1.5,
            hi=0.9,
            model_version="v1",
            features={"rms": 1.0},
            sample={"ts": 1.5, "accel_g": 0.1},
        )
        self.assertEqual(set(msg), {"structure_id", "seq", "ts", "hi", "model_version"})
        self.assertEqual(msg["hi"], 0.9)

    def test_values_pass_through_unchanged(self):
        values = {
            "structure_id": "s-1",
            "seq": 7,
            "ts": 1.5,
            "hi": 0.9,
            "model_version": "v1",
        }
        self.assertEqual(main.build_message(**values), values)

    def test_missing_allowed_field_raises(self):
        with self.assertRaises(KeyError):
            main.build_message(structure_id="s-1", seq=1, ts=1.5, model_version="v1")


class MainLoopTest(unittest.TestCase):
    def test_main_queues_only_allowed_fields(self):
        self.addCleanup(main.pending.clear)
        samples = [{"ts": 1.0, "accel_g": 0.1}, {"ts": 2.0, "accel_g": 0.2}]
        with mock.patch.object(main, "WINDOW", 2), mock.patch.object(
            main.sensor, "stream", return_value=iter(samples)
        ), mock.patch.object(
            main.transform, "features", return_value=[0.3, 0.4]
        ), mock.patch.object(
            main, "HealthModel"
        ) as model_cls, mock.patch.object(
            main, "flush"
        ), mock.patch.object(
            main, "log"
        ):  # keep test lines out of the real edge.log
            model_cls.return_value.predict.return_value = 0.5
            model_cls.return_value.version = "v9"
            main.main()
        self.assertEqual(
            main.pending,
            [
                {
                    "structure_id": main.STRUCTURE_ID,
                    "seq": 1,
                    "ts": 2.0,
                    "hi": 0.5,
                    "model_version": "v9",
                },
            ],
        )


if __name__ == "__main__":
    unittest.main()
