# /// script
# dependencies = ["numpy"]
# ///
"""Exercise the Mac bridge with a known speaker and a simulated room."""

import ctypes as c
import platform
import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np

root = Path(__file__).resolve().parents[1]
cache = root / ".cache" / f"aec-{platform.machine()}"
rate = 48000


def samples(path):
    with wave.open(str(path)) as source:
        assert source.getsampwidth() == 2 and source.getnchannels() == 1
        return np.frombuffer(
            source.readframes(source.getnframes()), dtype="<i2"
        ).astype("f") / 32768, source.getframerate()


def run(lib, reference, original_rate, recorded):
    handle = lib.postie_aec_create(rate)
    assert handle
    lib.postie_aec_render(
        handle, reference.ctypes.data, len(reference), original_rate, 0.0
    )
    result = recorded.astype("f", copy=True)
    for n in range(0, len(result), 4800):
        piece = result[n : n + 4800]
        lib.postie_aec_capture(handle, piece.ctypes.data, len(piece), n / rate)
    lib.postie_aec_destroy(handle)
    return result


def main():
    subprocess.run([root / "Audio/build.sh"], check=True)
    with tempfile.TemporaryDirectory() as tmp:
        library = Path(tmp) / "aec.dylib"
        subprocess.run(
            [
                "xcrun",
                "clang++",
                "-dynamiclib",
                "-framework",
                "CoreFoundation",
                cache / "PostieAEC.o",
                cache / "WebRTC.a",
                "-o",
                library,
            ],
            check=True,
        )
        lib = c.CDLL(str(library))
        lib.postie_aec_create.restype = c.c_void_p
        lib.postie_aec_destroy.argtypes = [c.c_void_p]
        lib.postie_aec_render.argtypes = [
            c.c_void_p,
            c.c_void_p,
            c.c_int,
            c.c_int,
            c.c_double,
        ]
        lib.postie_aec_capture.argtypes = [c.c_void_p, c.c_void_p, c.c_int, c.c_double]
        tts, sr = samples(root / "Preview/Sulafat.wav")
        reference = np.tile(tts, 3)
        speaker = np.repeat(reference, rate // sr)
        path = Path(tmp) / "listener.wav"
        subprocess.run(
            [
                "say",
                "-o",
                path,
                "--file-format=WAVE",
                "--data-format=LEI16@48000",
                "Wait a minute. What time is my appointment today?",
            ],
            check=True,
        )
        voice, voice_rate = samples(path)
        assert voice_rate == rate
        near = np.zeros_like(speaker)
        start = 4 * rate
        near[start : start + len(voice)] = voice
        for ms in (8, 45, 95):
            # Direct echo plus two weaker reflections.
            echo = sum(
                amp * np.roll(speaker, 48 * (ms + lag))
                for amp, lag in [(0.35, 0), (-0.08, 12), (0.04, 35)]
            )
            clean = run(lib, reference, sr, echo)
            attenuation = 20 * np.log10(
                np.linalg.norm(echo[rate:]) / np.linalg.norm(clean[rate:])
            )
            mixed = run(lib, reference, sr, echo + near)
            # Compare to near speech across the processor's buffering delay.
            corr = max(
                np.dot(np.roll(near, delay), mixed)
                / (np.linalg.norm(near) * np.linalg.norm(mixed))
                for delay in range(2000)
            )
            print(
                f"{ms} ms echo · {attenuation:.1f} dB attenuation after 1s · near correlation {corr:.2f}"
            )
            assert attenuation > 12 and corr > 0.5


if __name__ == "__main__":
    main()
