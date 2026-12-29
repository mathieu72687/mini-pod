#!/bin/sh
# Install everything needed to build and test the firmware in one folder, outside the repository.
# About 3.5 GB. Needs git and Python 3.12 or later. Run it once.
set -eu

DIR=${MINI_POD_TOOLS:-$HOME/.cache/mini-pod/firmware}
mkdir -p "$DIR"
cd "$DIR"

git clone -q --depth 1 -b v4.5.1 https://github.com/zephyrproject-rtos/zephyr
python3 -m venv venv
. venv/bin/activate
# The last line is what Zephyr's test runner (twister) needs.
pip install -q west==1.5.0 cmake==4.1.2 ninja -r zephyr/scripts/requirements-base.txt \
	colorama ply junitparser natsort pytest python-dotenv

# Of Zephyr's many modules, only the Arm headers and the STM32 drivers.
west init -l zephyr
west config manifest.project-filter -- '-.*,+cmsis_6,+hal_stm32'
west update --narrow -o=--depth=1

# The compiler for Arm only, and QEMU. The version is the one this Zephyr asks for.
west sdk install --install-dir "$DIR/sdk" --gnu-toolchains arm-zephyr-eabi \
	${GITHUB_TOKEN:+--personal-access-token "$GITHUB_TOKEN"}

cat > env.sh <<END
. "$DIR/venv/bin/activate"
export ZEPHYR_BASE="$DIR/zephyr"
export ZEPHYR_SDK_INSTALL_DIR="$DIR/sdk"
END
echo "Done. In each new terminal: . $DIR/env.sh"
