#!/bin/sh
# Compile core/pod.c to web/pod.wasm. Run it from simulator/ with: uv run sh web/build.sh
set -e
cd "$(dirname "$0")"
python -m ziglang cc -target wasm32-freestanding -std=c11 -Os -Wall -Werror -s -nostdlib \
	-Wl,--no-entry -Wl,--export-dynamic -Wl,-z,stack-size=4096 \
	-o pod.wasm wasm.c ../../core/pod.c
