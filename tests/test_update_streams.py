import unittest

from scripts.update_streams import status_block


class StatusBlockTests(unittest.TestCase):
    def test_pipe_characters_are_escaped_in_markdown_cells(self):
        stream = {
            "key": "test-camera",
            "name": "Camera | North",
            "attrs": {"group-title": "Zone | West"},
        }

        rendered = status_block(
            [stream],
            {"test-camera": (True, "OK")},
            {"test-camera": {"uptime_pct": 100, "recent": [True, False]}},
            {"test-camera": {"resolution": "1280x720"}},
        )

        self.assertIn(
            "| Camera \\| North | Zone \\| West | 🟢 | 100% | ▰▱ | 1280x720 |",
            rendered,
        )


if __name__ == "__main__":
    unittest.main()
