"""Run with: python3 -m unittest discover tests"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "host"))
import host


class HostTest(unittest.TestCase):
    def test_accepts_a_valid_clip(self):
        clip = {"videoId": "dQw4w9WgXcQ", "start": 0, "end": 12.5}
        self.assertEqual(host.validate(clip), ("dQw4w9WgXcQ", 0, 12.5))

    def test_rejects_bad_input(self):
        good = {"videoId": "dQw4w9WgXcQ", "start": 1, "end": 2}
        for change in ({"videoId": "--exec=evil"}, {"videoId": None}, {"start": 2}, {"start": -1},
                       {"end": "2"}, {"end": float("nan")}, {"end": None}, {"start": True}):
            with self.subTest(change), self.assertRaises(ValueError):
                host.validate(good | change)

    def test_label(self):
        self.assertEqual(host.label(83.5), "01m23.5s")
        self.assertEqual(host.label(3723), "1h02m03.0s")
        self.assertEqual(host.label(59.96), "01m00.0s")

    def test_video_id_starting_with_a_dash_is_not_an_option(self):
        command = host.build_command("-abcdefghij", 1, 2, Path("/tmp"))
        self.assertEqual(command[-2:], ["--", "https://www.youtube.com/watch?v=-abcdefghij"])


if __name__ == "__main__":
    unittest.main()
