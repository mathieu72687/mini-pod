# Gateway

The Linux side of the pod, in C: it reads the pod's CAN messages, publishes them to an MQTT broker, and
sends light commands back. The CAN messages are described in [`../docs/protocol.md`](../docs/protocol.md).

```
pod --CAN 0x101--> podgw --> MQTT pod/<id>/status, pod/<id>/availability
pod <--CAN 0x201-- podgw <-- MQTT pod/<id>/light/set
```

| Topic | Retained | Content |
|---|---|---|
| `pod/<id>/status` | yes | `{"state":"occupied","occupied":true,"co2_ppm":1000,"fan":42,"light":70,"lost":0,"rejected":0}` |
| `pod/<id>/availability` | yes | `online` or `offline`; read it before you trust `status` |
| `pod/<id>/light/set` | must not be | `0` to `100`, as text |

`co2_ppm` is `null` when the sensor has no valid value. `lost` counts gaps in the pod's counter and `rejected`
the messages that were ignored, both since podgw started.

## Files

| File | Role |
|---|---|
| `frame.c`, `frame.h` | the messages: CRC, checks, JSON. No I/O, tested anywhere |
| `podgw.c` | the I/O: one process, one thread, one `poll()` loop over the CAN and MQTT sockets |
| `podgw.service` | systemd unit: restart, no privileges, few system calls |
| `update/podup.py` | signed updates with two slots and automatic rollback |
| `fake_pod.py` | a simulated pod for demos and tests |
| `tests/` | unit tests, and `e2e.py` for Linux |

## How it behaves

- **Pod silent for 3 s**: `offline`. Messages with a wrong CRC do not count as a sign of life.
- **podgw stops or crashes**: the broker publishes `offline` itself (MQTT last will).
- **Broker away**: podgw tries again every second, then publishes the current state and subscribes again.
  States from the time in between are not kept.
- **CAN interface down**: podgw waits for it to come back.

## Try it (Ubuntu 24.04, in a VM)

```sh
sudo apt install gcc make pkg-config libmosquitto-dev mosquitto mosquitto-clients \
    python3-can python3-cryptography linux-modules-extra-$(uname -r)
make build/podgw
sudo modprobe vcan && sudo ip link add vcan0 type vcan && sudo ip link set vcan0 up

./build/podgw vcan0 demo &
python3 fake_pod.py vcan0 &
mosquitto_sub -v -t 'pod/demo/#'

# In a second terminal, once the first one shows "online": the light goes from 70 to 35
mosquitto_pub -t pod/demo/light/set -m 35
```

## Updates

`podup.py` replaces **one application**. It does not update the system image, the kernel or itself, as Mender
or RAUC can.

A bundle is a 64-byte Ed25519 signature followed by a tar.gz. `install` checks the signature before it unpacks
anything, unpacks into the slot that is not in use (`/opt/podgw/a` or `b`), switches the link `current` with one
`rename()`, restarts the service and checks it. If the check does not pass three times in a row within 20 s, the
link goes back to the old slot and the service restarts.

```sh
# On the developer's machine. The private key stays there, outside the repository.
openssl genpkey -algorithm ed25519 -out private.pem
openssl pkey -in private.pem -pubout -out public.pem
mkdir -p build/app && cp build/podgw build/app/
python3 update/podup.py pack build/app build/podgw.bundle --key private.pem

# On the gateway, with podgw.service already in /etc/systemd/system/
sudo python3 update/podup.py install build/podgw.bundle --root /opt/podgw --key public.pem \
    --restart "systemctl restart podgw" \
    --check "mosquitto_sub -t pod/demo/availability -C 1 -W 2 | grep -qx online"
```

This check needs the pod to be on: `online` proves that the new version reads the CAN bus and reaches the broker.

## Tests

`make test` runs the unit tests (macOS or Linux). `make e2e` installs the service and tests the whole chain; it
changes the system, so use a throwaway VM.

Last run, on 29 December 2026, in a new Ubuntu 24.04 VM (arm64, kernel 6.8, mosquitto 2.0.18):

| Command | Result |
|---|---|
| `make test` | 7 C tests (with the address and undefined-behaviour sanitizers) and 8 Python tests pass; also on macOS |
| `make e2e` | 9 tests pass in 45 s, with a **simulated** bus and pod |

Both also pass on GitHub's Ubuntu machines (x86-64), which run them at each change.

The end-to-end tests cover: a state change reaches MQTT; a wrong CRC is ignored and counted; `offline` after
3 s of silence (3.06 s measured); a light command goes out; a retained one is not replayed; the broker stops and
comes back; podgw is killed; the CAN interface goes down and up; a broken update is rolled back and a tampered
bundle refused.

In the same kind of VM, podgw used 3.3 MB of memory and `systemd-analyze security podgw` gave 1.5 (0 is the most
confined, 10 the least).

## Limits

- No TLS and no password towards the broker: it is meant to run on the same machine. A connection to a remote
  broker that does not answer would block the loop, because `mosquitto_reconnect()` waits.
- A light command is sent once, and lost if podgw is not connected to the broker at that moment. The pod does not acknowledge it, and reports its light as 0 while it is empty.
- If the pod restarts in less than 3 s, its counter goes back to 0 and `lost` jumps.
- `podup.py` accepts an older bundle if it is correctly signed. If the power fails between the switch and the end
  of the check, the new version stays in place without having been confirmed.

## Not tested

- A real CAN bus, a real pod or a real board: the bus is `vcan` and the pod is `fake_pod.py`.
- Power cuts, long runs, a remote broker, and a broker that stops answering without closing the connection.
