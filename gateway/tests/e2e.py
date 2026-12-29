"""End to end on Linux: simulated pod -> vcan0 -> podgw under systemd -> mosquitto, and back.

Needs root, and changes the system: run it only in a throwaway VM or a CI runner.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

import can

HERE = Path(__file__).resolve().parent
GATEWAY = HERE.parent
sys.path[:0] = [str(HERE), str(GATEWAY)]
from fake_pod import COMMAND_ID, STATUS_ID, command_light, status_frame
from test_podup import write_keys

ROOT = Path("/opt/podgw")
UNIT = Path("/etc/systemd/system/podgw.service")
DROP_IN = Path("/etc/systemd/system/podgw.service.d/e2e.conf")
CHECK = "mosquitto_sub -t pod/test/availability -C 1 -W 2 | grep -qx online"


def sh(*command):
    subprocess.run(command, check=True)


def retained(topic):
    """The value a client that connects now would get."""
    result = subprocess.run(["mosquitto_sub", "-t", f"pod/test/{topic}", "-C", "1", "-W", "1"],
                            capture_output=True, text=True)
    return result.stdout.strip()


def status():
    return json.loads(retained("status") or "{}")


def podgw_pid():
    return subprocess.check_output(["systemctl", "show", "-P", "MainPID", "podgw"], text=True).strip()


def wait_for(condition, timeout):
    """Seconds until condition() is true."""
    start = time.monotonic()
    while not condition():
        if time.monotonic() - start > timeout:
            raise AssertionError(f"still false after {timeout} s")
        time.sleep(0.05)
    return time.monotonic() - start


def pack(name, script=None):
    """A signed bundle with the real podgw, or with a shell script in its place."""
    app = E2E.dir / name
    app.mkdir()
    if script is None:
        shutil.copy(GATEWAY / "build/podgw", app / "podgw")
    else:
        (app / "podgw").write_text(script)
        (app / "podgw").chmod(0o755)
    bundle = E2E.dir / f"{name}.bundle"
    sh(sys.executable, GATEWAY / "update/podup.py", "pack", app, bundle, "--key", E2E.private)
    return bundle


def install(bundle):
    return subprocess.run(
        [sys.executable, GATEWAY / "update/podup.py", "install", bundle, "--root", ROOT, "--key", E2E.public,
         "--restart", "systemctl restart podgw", "--check", CHECK], capture_output=True, text=True)


class E2E(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if ROOT.exists() or UNIT.exists():
            raise RuntimeError("podgw is already installed here: use a throwaway VM")
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        cls.addClassCleanup(cls.remove)
        cls.dir = Path(temporary.name)
        cls.private, cls.public = write_keys(cls.dir, "key")

        sh("modprobe", "vcan")
        if not Path("/sys/class/net/vcan0").exists():
            sh("ip", "link", "add", "vcan0", "type", "vcan")
        sh("ip", "link", "set", "vcan0", "up")
        sh("systemctl", "start", "mosquitto")
        shutil.copy(GATEWAY / "podgw.service", UNIT)
        DROP_IN.parent.mkdir(exist_ok=True)
        DROP_IN.write_text("[Service]\nEnvironment=POD_CAN=vcan0 POD_ID=test\n")
        sh("systemctl", "daemon-reload")

        cls.bus = can.Bus(interface="socketcan", channel="vcan0")
        cls.addClassCleanup(lambda: cls.bus.shutdown())  # a test may replace it
        with cls.simulated_pod():
            result = install(pack("version1"))
        if result.returncode != 0:
            raise RuntimeError(result.stderr)

    @classmethod
    def remove(cls):
        subprocess.run(["systemctl", "stop", "podgw"])
        shutil.rmtree(ROOT, ignore_errors=True)
        shutil.rmtree(DROP_IN.parent, ignore_errors=True)
        UNIT.unlink(missing_ok=True)
        sh("systemctl", "daemon-reload")

    @staticmethod
    def simulated_pod():
        """fake_pod.py in the background, stopped at the end of the with block."""
        class Pod(subprocess.Popen):
            def __exit__(self, *args):
                self.terminate()
                super().__exit__(*args)
        return Pod([sys.executable, GATEWAY / "fake_pod.py", "vcan0"])

    counter = 0

    def send(self, state="occupied", co2=1000, damage=0):
        data = bytearray(status_frame(state, 42, 70, co2, E2E.counter))
        data[7] ^= damage
        if not damage:
            E2E.counter = (E2E.counter + 1) % 256
        self.bus.send(can.Message(arbitration_id=STATUS_ID, data=data, is_extended_id=False))

    def commands(self, seconds):
        """The light values of the command frames seen on the bus during this time."""
        lights = []
        end = time.monotonic() + seconds
        while (left := end - time.monotonic()) > 0:
            message = self.bus.recv(left)
            if message and message.arbitration_id == COMMAND_ID:
                lights.append(command_light(message.data))
        return lights

    def test_state_change_reaches_mqtt(self):
        self.send("occupied", co2=1000)
        wait_for(lambda: status().get("state") == "occupied", 2)
        self.send("free", co2=None)
        wait_for(lambda: status().get("state") == "free", 2)
        self.assertEqual({**status(), "lost": 0, "rejected": 0},
                         {"state": "free", "occupied": False, "co2_ppm": None, "fan": 42, "light": 70,
                          "lost": 0, "rejected": 0})
        self.assertEqual(retained("availability"), "online")

    def test_bad_crc_is_ignored_and_counted(self):
        self.send(co2=1000)
        wait_for(lambda: status().get("co2_ppm") == 1000, 2)
        before = status()["rejected"]
        self.send(co2=2000, damage=0x01)
        time.sleep(0.3)
        self.assertEqual(status()["co2_ppm"], 1000)
        self.send(co2=1001)
        wait_for(lambda: status()["co2_ppm"] == 1001, 2)
        self.assertEqual(status()["rejected"], before + 1)

    def test_offline_after_3_seconds_even_if_bad_frames_arrive(self):
        self.send()
        start = time.monotonic()
        wait_for(lambda: retained("availability") == "online", 2)

        def offline():
            self.send(damage=0x01)
            return retained("availability") == "offline"
        wait_for(offline, 5)
        elapsed = time.monotonic() - start
        print(f"offline after {elapsed:.2f} s ", end="", file=sys.stderr)
        self.assertTrue(3.0 <= elapsed <= 3.6, elapsed)

    def test_light_command_goes_out(self):
        for text in ["35", "101", "on"]:
            sh("mosquitto_pub", "-t", "pod/test/light/set", "-m", text)
        self.assertEqual(self.commands(1), [35])

    def test_retained_command_is_not_replayed(self):
        sh("mosquitto_pub", "-t", "pod/test/light/set", "-m", "20", "-r")
        try:
            self.assertEqual(self.commands(0.5), [20])  # live: obeyed
            sh("systemctl", "restart", "podgw")
            self.assertEqual(self.commands(2), [])  # replayed by the broker: ignored
        finally:
            sh("mosquitto_pub", "-t", "pod/test/light/set", "-n", "-r")

    def test_broker_goes_away_and_comes_back(self):
        self.send("occupied")
        wait_for(lambda: status().get("state") == "occupied", 2)
        pid = podgw_pid()
        sh("systemctl", "stop", "mosquitto")
        self.send("purge")
        time.sleep(1.5)
        sh("systemctl", "start", "mosquitto")
        elapsed = wait_for(lambda: status().get("state") == "purge", 5)
        print(f"back after {elapsed:.2f} s ", end="", file=sys.stderr)
        sh("mosquitto_pub", "-t", "pod/test/light/set", "-m", "36")
        self.assertEqual(self.commands(1), [36])  # subscribed again
        self.assertEqual(podgw_pid(), pid)  # the same process, not one that systemd restarted

    def test_last_will_when_the_gateway_is_killed(self):
        self.send()
        wait_for(lambda: retained("availability") == "online", 2)
        sh("systemctl", "kill", "-s", "KILL", "podgw")
        wait_for(lambda: retained("availability") == "offline", 1)  # less than the 3 s silence
        with self.simulated_pod():
            wait_for(lambda: retained("availability") == "online", 6)  # systemd restarted it

    def test_can_interface_goes_down_and_comes_back(self):
        pid = podgw_pid()
        sh("ip", "link", "set", "vcan0", "down")
        time.sleep(0.5)
        sh("ip", "link", "set", "vcan0", "up")
        with self.simulated_pod():
            wait_for(lambda: retained("availability") == "online", 3)
        self.assertEqual(podgw_pid(), pid)
        E2E.bus.shutdown()
        E2E.bus = can.Bus(interface="socketcan", channel="vcan0")

    def test_updates(self):
        before = os.readlink(ROOT / "current")
        other = "b" if before == "a" else "a"
        with self.simulated_pod():
            # Signed, started, "active" for systemd, but it does not do the job.
            result = install(pack("broken", "#!/bin/sh\nexec sleep 1000\n"))
            print(result.stderr.strip(), file=sys.stderr)
            self.assertEqual(result.returncode, 1)
            self.assertIn(f"back to slot {before}, which is healthy", result.stderr)
            self.assertEqual(os.readlink(ROOT / "current"), before)

            good = pack("version2")
            tampered = bytearray(good.read_bytes())
            tampered[-100] ^= 1
            (self.dir / "tampered").write_bytes(tampered)
            result = install(self.dir / "tampered")
            print(result.stderr.strip(), file=sys.stderr)
            self.assertEqual(result.returncode, 1)
            self.assertIn("bad signature", result.stderr)
            self.assertEqual(os.readlink(ROOT / "current"), before)
            self.assertIn("sleep", (ROOT / other / "podgw").read_text())  # the slot was not touched

            result = install(good)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(os.readlink(ROOT / "current"), other)


if __name__ == "__main__":
    unittest.main()
