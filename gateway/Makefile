CFLAGS ?= -O2 -g
CFLAGS += -std=c11 -Wall -Wextra -Wpedantic -I. -I../core
PYTHON ?= python3

build/podgw: podgw.c frame.c frame.h ../core/pod.h
	mkdir -p build
	$(CC) $(CFLAGS) podgw.c frame.c -o $@ $$(pkg-config --cflags --libs libmosquitto)

build/test_frame: tests/test_frame.c frame.c frame.h ../core/pod.h
	mkdir -p build
	$(CC) $(CFLAGS) -fsanitize=address,undefined tests/test_frame.c frame.c -o $@

# Unit tests: no Linux, no bus, no broker.
test: build/test_frame
	./build/test_frame
	$(PYTHON) -m unittest discover -s tests

# Changes the system it runs on (vcan0, a systemd unit, /opt/podgw): only in a throwaway VM.
e2e: build/podgw
	sudo $(PYTHON) tests/e2e.py -v

clean:
	$(PYTHON) -c "import shutil; shutil.rmtree('build', ignore_errors=True)"

.PHONY: test e2e clean
