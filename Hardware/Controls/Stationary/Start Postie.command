#!/bin/bash
# Run on the Mac. The Pi owns the camera. The Mac reads only greeting text.
set -euo pipefail
cd "$(dirname "$0")"
echo "POSTIE     •     Stationary greeting test"
echo "USB webcam on Pi   /   Voice on Mac   /   Control-C to stop"
echo
if [ ! -f postie.py ]; then
    echo "Keep Start Postie.command and postie.py in the same folder."
    exit 1
fi
if [ "$#" -gt 0 ]; then
    target=$1
else
    read -r -p "Pi login, username@hostname or username@IP [postie@postie.local]  " target
    target=${target:-postie@postie.local}
fi
if ! [[ "$target" =~ ^[a-zA-Z0-9_][a-zA-Z0-9._-]*@[a-zA-Z0-9][a-zA-Z0-9.-]*$ ]]; then
    echo "Enter the Pi username and address, such as alex@raspberrypi.local"
    exit 1
fi
device_arg=""
if [ "$#" -gt 1 ]; then
    if ! [[ "$2" =~ ^/dev/video[0-9]+$ ]]; then
        echo "Use a device name such as /dev/video2"
        exit 1
    fi
    device_arg="--device $2"
fi
# The Pi executes the program from stdin. It does not save a script or install a service.
IFS= read -r -d '' remote <<'PI_SETUP' || :
set -e
if ! grep -aq 'Raspberry Pi' /proc/device-tree/model 2>/dev/null; then
    echo "I could not verify this is a Raspberry Pi. Check the address."
    exit 1
fi
echo "Connected to $(hostname)."
if ! /usr/bin/python3 -c 'import cv2' 2>/dev/null ||
   [ ! -r /usr/share/opencv4/haarcascades/haarcascade_frontalface_default.xml ]; then
    echo "This Pi needs python3-opencv and opencv-data. Installation requires internet."
    printf "Update package lists and install them now? [y/N] "
    read -r answer
    case "$answer" in
        y|Y|yes|YES) sudo apt-get update && sudo apt-get install --no-install-recommends python3-opencv opencv-data || exit 1 ;;
        *) echo "Leaving the packages unchanged."; exit 1 ;;
    esac
fi
PI_SETUP
remote="$remote
exec /usr/bin/python3 -u - $device_arg <<'POSTIE_SOURCE'
$(cat postie.py)
POSTIE_SOURCE"
# tee preserves prompts without newlines, including sudo and the package manager.
speak() {
    local line words
    while IFS= read -r line; do
        line=${line%$'\r'}
        case "$line" in
            "Postie > "[A-Za-z]*)
                words=${line#Postie > }
                say -r 170 "$words" || echo "Mac speech unavailable. Read the greeting above." >&2
                ;;
        esac
    done
}
if ssh -t -o ConnectTimeout=12 -o ServerAliveInterval=10 -o ServerAliveCountMax=3 "$target" "$remote" | tee >(speak); then
    echo "Postie session closed."
else
    code=$?
    if [ "$code" -ne 130 ]; then
        echo "See the message above. For SSH issues, check the Pi username, address, network and SSH setting."
    fi
    exit "$code"
fi
