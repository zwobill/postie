#!/usr/bin/env python3
"""Postie 44B.15 • one supervised pulse. No hardware access without an explicit mode."""
import argparse
import fcntl
from pathlib import Path
import signal
import subprocess
import time

DIRECTIONS = {"test-a": (1, 0), "test-b": (0, 1), "forward": (1, 1),
              "back": (-1, -1), "left": (-1, 1), "right": (1, -1), "stop": (0, 0)}

def parse(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=DIRECTIONS)
    p.add_argument("--seconds", type=float, default=.25)
    p.add_argument("--duty", type=float, default=.24, help="absolute duty ceiling")
    p.add_argument("--rpm", type=float, default=14, help="two-wheel target speed")
    for name in ("motor-signs", "encoder-signs"):
        p.add_argument("--"+name, nargs=2, choices=(-1,1), type=int, metavar=("A","B"))
    p.add_argument("--cpr", nargs=2, type=float, metavar=("A","B"), help="measured raw counts per wheel turn")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--lifted", action="store_true", help="secured, wheels clear, TI removed")
    mode.add_argument("--floor", action="store_true", help="supervised level floor, TI removed")
    a = p.parse_args(argv)
    a.probe = a.action.startswith("test-")
    if not (.15 <= a.seconds <= .45 and .1 <= a.duty <= .32 and 8 <= a.rpm <= 24):
        p.error("Use 0.15–0.45 s, 0.10–0.32 duty and 8–24 rpm.")
    if a.probe and a.floor:
        p.error("Single-channel probes require a secured, lifted motor.")
    if a.cpr and any(not 100 <= n <= 10000 for n in a.cpr):
        p.error("Check measured counts per wheel turn.")
    if a.action != "stop" and not a.probe and not (a.motor_signs and a.encoder_signs and a.cpr):
        p.error("Both wheels need measured --motor-signs, --encoder-signs and --cpr.")
    return a

def power_check():
    report = subprocess.check_output(["vcgencmd","get_throttled"],text=True,timeout=2).strip()
    if not report.startswith("throttled=") or int(report.split("=")[1],0):
        raise RuntimeError("Resolve power or thermal flags before testing. " + report)

def clipped(x, lower, upper):
    return max(lower, min(upper, x))

def pulse(board, a, clock=time.monotonic, pause=time.sleep):
    """A probe discovers direction. Calibrated runs regulate each wheel independently."""
    directions = DIRECTIONS[a.action]
    def read():
        return [e.count() for e in board.encoders]
    def check():
        if board.switch_pressed() or board.watchdog_timeout_occurred() or not board.is_watchdog_active():
            raise InterruptedError("Button pressed or watchdog fault")
    try:
        board.disable_motors()
        if a.action == "stop":
            return (0,0)
        if board.switch_pressed():
            raise InterruptedError("Release HAT button")
        board.set_watchdog_control(32)  # nominal 204.8 ms
        board.activate_watchdog()
        board.feed_watchdog()
        check()
        origin = last = read()
        speed, integral, trend = [0.,0.], [0.,0.], [0,0]
        start = previous = clock()
        changed = [start,start]
        while True:
            check()
            counts = read()
            now = clock()
            elapsed, dt = now-start, now-previous
            if dt > .06:
                raise RuntimeError("Feedback loop late")
            levels = [0.,0.]
            for i, direction in enumerate(directions):
                step = counts[i]-last[i]
                total = counts[i]-origin[i]
                if not direction:
                    if abs(total)>2:
                        raise RuntimeError("Inactive encoder moving. Check for crossed ports.")
                    continue
                if abs(step)>max(12, .02+10000*dt):
                    raise RuntimeError("Implausible encoder increment")
                if abs(total)>=3 and trend[i]==0:
                    trend[i] = 1 if total>0 else -1
                if step:
                    changed[i]=now
                if now-changed[i]>.105 or (elapsed>=.12 and abs(total)<3):
                    raise RuntimeError("No reliable feedback on " + "AB"[i])
                if a.probe:
                    if trend[i]*step < -2:
                        raise RuntimeError("Unstable encoder direction")
                    levels[i] = a.duty
                    continue
                sense = a.encoder_signs[i]*direction
                if step*sense < -2 or total*sense < -2:
                    raise RuntimeError("Encoder sign or motor direction mismatch on " + "AB"[i])
                if dt>0:
                    rpm = step*sense*60/(a.cpr[i]*dt)
                    speed[i] += (rpm-speed[i])*dt/(.035+dt)
                if speed[i]>max(40, 2.4*a.rpm):
                    raise RuntimeError("Excess speed. Check counts per turn.")
                error = a.rpm-speed[i]
                integral[i] = clipped(integral[i]+error*dt, -2., 2.)
                # Starting values only. Tune after measuring the actual drivetrain.
                duty = clipped(.07+.006*a.rpm+.0045*error+.022*integral[i],0,a.duty)
                levels[i] = direction*a.motor_signs[i]*duty
            if elapsed>=a.seconds:
                break
            board.feed_watchdog()
            scale = min(1., (elapsed+.02)/.065, (a.seconds-elapsed)/.05)
            for i, direction in enumerate(directions):
                if direction:
                    board.motors[i].duty(levels[i]*scale)
            last, previous = counts, now
            pause(.014)
    finally:
        # Attempt both shutdowns even if a bus write fails. Stop refreshing on failure.
        try:
            board.motors[0].disable()
        finally:
            board.motors[1].disable()
    # Include coast in the count used for comparison to a physical wheel mark.
    settled = clock()
    last = read()
    while clock()-settled < .12:
        check()
        if clock()-now>.65:
            raise RuntimeError("Motion did not settle after disable")
        board.feed_watchdog()
        pause(.015)
        new = read()
        if new != last:
            settled = clock()
        last = new
    return tuple(n-o for n,o in zip(last,origin))

def abort(*_):
    raise InterruptedError("Stop requested")

def main():
    a = parse()
    if not (a.lifted or a.floor):
        print("Dry run.", a.action, "No hardware accessed.")
        return
    for sig in (signal.SIGINT,signal.SIGTERM,signal.SIGHUP):
        signal.signal(sig,abort)
    with open(Path.home()/".postie-drive.lock","a") as f:
        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if a.action!="stop":
            power_check()
        from inventorhatmini import InventorHATMini
        board=InventorHATMini(motor_gear_ratio=100,init_servos=False,init_leds=False,start_muted=True)
        counts=pulse(board,a)
        print("Outputs disabled. Raw change including coast, A and B",counts,flush=True)
        if a.action!="stop":
            power_check()

if __name__ == "__main__":
    main()
