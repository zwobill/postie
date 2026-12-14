#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
export MACOSX_DEPLOYMENT_TARGET=14.0
cache="../.cache/aec-$(uname -m)"
src="$cache/webrtc-audio-processing-1.3"
build="$src/standalone"
mkdir -p "$cache"
if [[ ! -f "$cache/WebRTC.a" ]]; then
    archive="$cache/webrtc.tar.xz"
    if [[ ! -f "$src/meson.build" ]]; then
        curl --fail --location --retry 2 -o "$archive" \
            https://freedesktop.org/software/pulseaudio/webrtc-audio-processing/webrtc-audio-processing-1.3.tar.xz
        echo "2365e93e778d7b61b5d6e02d21c47d97222e9c7deff9e1d0838ad6ec2e86f1b9  $archive" | shasum -a 256 -c -
        tar -xf "$archive" -C "$cache"
    fi
    # The bundled Meson wrap pins the source and patch hashes for Abseil.
    if [[ ! -f "$build/build.ninja" ]]; then
        uvx --with ninja meson@1.12.1 setup "$build" "$src" --default-library=static --buildtype=release --wrap-mode=forcefallback
    fi
    uvx --with ninja meson@1.12.1 compile -C "$build" -j 4
    find "$build" -name '*.a' -print > "$cache/archives"
    xcrun libtool -static -no_warning_for_no_symbols -o "$cache/WebRTC.a" -filelist "$cache/archives"
    cat "$src/COPYING" "$src/subprojects/abseil-cpp-20230125.1/LICENSE" > "$cache/WebRTC-Notices.txt"
fi
if [[ ! -f "$cache/PostieAEC.o" || PostieAEC.cpp -nt "$cache/PostieAEC.o" || PostieAEC.h -nt "$cache/PostieAEC.o" ]]; then
    xcrun clang++ -O2 -std=c++17 -DWEBRTC_MAC -DWEBRTC_POSIX -I"$src/webrtc" \
        -I"$src/subprojects/abseil-cpp-20230125.1" -c PostieAEC.cpp -o "$cache/PostieAEC.o"
fi
