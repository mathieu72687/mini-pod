import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import fake_pod


class FakePodTest(unittest.TestCase):
    def test_status_is_the_reference_of_the_protocol(self):
        frame = fake_pod.status_frame("occupied", fan=42, light=70, co2=1000, counter=7)
        self.assertEqual(frame.hex(" "), "01 03 2a 46 e8 03 07 47")

    def test_command(self):
        body = bytes([35, 0, 0, 0, 0, 0, 9])
        good = body + bytes([fake_pod.crc8(body)])
        self.assertEqual(fake_pod.command_light(good), 35)
        self.assertIsNone(fake_pod.command_light(body + b"\0"))
        self.assertIsNone(fake_pod.command_light(good[:4]))


if __name__ == "__main__":
    unittest.main()
