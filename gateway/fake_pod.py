#!/usr/bin/env python3
"""A simulated pod: sends the status frame of docs/protocol.md every second and obeys light commands.

Its numbers are fixed by the options; the real logic is in core/pod.c.
"""
import argparse
import time

STATUS_ID = 0x101
COMMAND_ID = 0x201
STATES = ["free", "occupied", "grace", "purge"]


def crc8(data):
    crc = 0
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc << 1 ^ 0x07) & 0xFF if crc & 0x80 else crc << 1
    return crc


def status_frame(state, fan, light, co2, counter):
    """co2 is None when the sensor gives nothing."""
    occupied = state in ("occupied", "grace")
    flags = occupied | (co2 is not None) << 1
    body = bytes([STATES.index(state), flags, fan, light]) + (co2 or 0).to_bytes(2, "little") + bytes([counter])
    return body + bytes([crc8(body)])


def command_light(data):
    """The light asked for, or None if the command is not valid."""
    if len(data) != 8 or crc8(data[:7]) != data[7] or data[0] > 100:
        return None
    return data[0]


def main():
    import can  # here, so that the functions above can be tested without python-can

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("interface", nargs="?", default="vcan0")
    parser.add_argument("--state", choices=STATES, default="occupied")
    parser.add_argument("--fan", type=int, default=42)
    parser.add_argument("--co2", type=int, default=1000)
    args = parser.parse_args()

    light = 70
    counter = 0
    with can.Bus(interface="socketcan", channel=args.interface) as bus:
        while True:
            data = status_frame(args.state, args.fan, light, args.co2, counter)
            bus.send(can.Message(arbitration_id=STATUS_ID, data=data, is_extended_id=False))
            counter = (counter + 1) % 256
            next_status = time.monotonic() + 1.0
            while (left := next_status - time.monotonic()) > 0:
                message = bus.recv(left)
                if message is None or message.arbitration_id != COMMAND_ID:
                    continue
                asked = command_light(message.data)
                if asked is not None:
                    light = asked
                    print(f"light {light} %", flush=True)


if __name__ == "__main__":
    main()
