#!/usr/bin/env python3
"""Update one application, with a way back.

  pack     directory + private key -> bundle (a 64-byte Ed25519 signature, then a tar.gz)
  install  bundle + public key     -> the slot not in use, then "current" points to it

ROOT/a and ROOT/b are the two slots, ROOT/current a symbolic link to one of them. This replaces one
application, not the system image: for the kernel and the root file system, see Mender or RAUC.
"""
import argparse
import fcntl
import io
import os
import shutil
import subprocess
import sys
import tarfile
import time
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.serialization import load_pem_private_key, load_pem_public_key

SIGNATURE_SIZE = 64
CHECK_PERIOD_S = 1.0
CHECK_PASSES = 3  # in a row, so that a program that starts and then crashes is not accepted
CHECK_TIMEOUT_S = 20.0


class UpdateError(Exception):
    pass


def pack(directory, key_file, bundle_file):
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        tar.add(directory, arcname=".")
    key = load_pem_private_key(Path(key_file).read_bytes(), password=None)
    Path(bundle_file).write_bytes(key.sign(buffer.getvalue()) + buffer.getvalue())


def verified_archive(bundle_file, key_file):
    """The bytes that were checked are the bytes returned: the file is read only once."""
    bundle = Path(bundle_file).read_bytes()
    signature, archive = bundle[:SIGNATURE_SIZE], bundle[SIGNATURE_SIZE:]
    try:
        load_pem_public_key(Path(key_file).read_bytes()).verify(signature, archive)
    except InvalidSignature:
        raise UpdateError("bad signature, nothing was unpacked") from None
    return archive


def switch(root, slot):
    """rename() replaces the link in one step: "current" is the old slot or the new one, never absent."""
    new_link = root / "current.new"
    new_link.unlink(missing_ok=True)
    new_link.symlink_to(slot)
    os.replace(new_link, root / "current")
    os.sync()


def healthy(check):
    passes = 0
    deadline = time.monotonic() + CHECK_TIMEOUT_S
    while time.monotonic() < deadline:
        passes = passes + 1 if subprocess.run(check, shell=True).returncode == 0 else 0
        if passes == CHECK_PASSES:
            return True
        time.sleep(CHECK_PERIOD_S)
    return False


def install(bundle_file, root, key_file, restart, check):
    archive = verified_archive(bundle_file, key_file)
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    with open(root / "lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)  # an error if another update is running
        replace(archive, root, restart, check)


def replace(archive, root, restart, check):
    current = root / "current"
    old = os.readlink(current) if current.is_symlink() else None
    new = "b" if old == "a" else "a"

    if (root / new).exists():
        shutil.rmtree(root / new)
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
        tar.extractall(root / new, filter="data")  # refuses paths that leave the slot
    os.sync()  # the files must be on the disk before the link that leads to them

    switch(root, new)
    subprocess.run(restart, shell=True)
    if healthy(check):
        print(f"podup: slot {new} is running")
        return
    if old is None:
        raise UpdateError("the first version is not healthy, and there is no older one")
    switch(root, old)
    subprocess.run(restart, shell=True)
    state = "healthy" if healthy(check) else "NOT healthy either"
    raise UpdateError(f"slot {new} is not healthy: back to slot {old}, which is {state}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    p = commands.add_parser("pack")
    p.add_argument("directory")
    p.add_argument("bundle")
    p.add_argument("--key", required=True, help="private key, PEM")
    p = commands.add_parser("install")
    p.add_argument("bundle")
    p.add_argument("--root", required=True, help="directory of the two slots")
    p.add_argument("--key", required=True, help="public key, PEM")
    p.add_argument("--restart", required=True, help="command that restarts the application")
    p.add_argument("--check", required=True, help="command that succeeds when the application works")
    args = parser.parse_args()

    if args.command == "pack":
        pack(args.directory, args.key, args.bundle)
        return
    try:
        install(args.bundle, args.root, args.key, args.restart, args.check)
    except UpdateError as error:
        sys.exit(f"podup: {error}")


if __name__ == "__main__":
    main()
