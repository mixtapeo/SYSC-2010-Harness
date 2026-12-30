#!/usr/bin/env python3
"""Simple configurable signal generator for the MCP4725 12-bit I2C DAC on Raspberry Pi 5.

Can be used either as a command-line tool or imported as a Python module in student scripts.

CLI examples:
    python3 signal_generator.py --wave sine --freq 5
    python3 signal_generator.py --wave square --freq 10 --duty 0.25 --amp 1.0 --offset 1.65
    python3 signal_generator.py --wave triangle --freq 2 --duration 10 --bus 1 --address 0x60
    python3 signal_generator.py --wave dc --offset 2.0

Python module example:
    from signal_generator import SignalGenerator

    with SignalGenerator(bus=1) as gen:
        gen.run(wave="sine", frequency=5.0, amplitude=1.5, offset=1.65, duration=5.0)
"""

from __future__ import annotations

import argparse
import math
import sys
import threading
import time
from dataclasses import dataclass
from typing import Any, Optional, Tuple

DAC_MAX_RAW = 4095
DEFAULT_VDD = 3.3
DEFAULT_ADDRESSES: Tuple[int, ...] = (0x62, 0x60)
SUPPORTED_WAVES: Tuple[str, ...] = ("sine", "square", "triangle", "sawtooth", "dc")


def evaluate_waveform(wave: str, phase: float, duty: float = 0.5) -> float:
    """Evaluate a normalized waveform in [-1.0, 1.0] at cycle phase in [0.0, 1.0)."""
    p = phase % 1.0

    if wave == "sine":
        return math.sin(2.0 * math.pi * p)
    if wave == "square":
        return 1.0 if p < duty else -1.0
    if wave == "triangle":
        if p < 0.25:
            return 4.0 * p
        if p < 0.75:
            return 2.0 - 4.0 * p
        return 4.0 * p - 4.0
    if wave == "sawtooth":
        return 2.0 * p - 1.0
    if wave == "dc":
        return 0.0

    raise ValueError(
        f"Unsupported wave shape '{wave}'. Choose from: {', '.join(SUPPORTED_WAVES)}"
    )


def voltage_to_raw(voltage: float, vdd: float = DEFAULT_VDD) -> int:
    """Convert a voltage in [0, vdd] to a clamped 12-bit MCP4725 code (0..4095)."""
    if vdd <= 0:
        raise ValueError("vdd must be positive")
    clamped = max(0.0, min(vdd, voltage))
    raw = int(round((clamped / vdd) * DAC_MAX_RAW))
    return max(0, min(DAC_MAX_RAW, raw))


@dataclass(frozen=True)
class SignalConfig:
    """Validated waveform configuration."""

    wave: str = "sine"
    frequency: float = 1.0
    amplitude: float = DEFAULT_VDD / 2.0
    offset: float = DEFAULT_VDD / 2.0
    duty: float = 0.5
    phase_deg: float = 0.0
    sample_rate: Optional[float] = None

    def validate(self, vdd: float = DEFAULT_VDD) -> "SignalConfig":
        wave = self.wave.strip().lower()
        if wave not in SUPPORTED_WAVES:
            raise ValueError(
                f"Unsupported wave '{self.wave}'. Choose from: {', '.join(SUPPORTED_WAVES)}"
            )
        if wave != "dc" and self.frequency <= 0:
            raise ValueError(f"frequency must be > 0 for '{wave}' wave (got {self.frequency})")
        if wave == "dc" and self.frequency < 0:
            raise ValueError(f"frequency must be >= 0 (got {self.frequency})")
        if self.amplitude < 0:
            raise ValueError(f"amplitude must be >= 0 (got {self.amplitude})")
        if not (0.0 < self.duty < 1.0):
            raise ValueError(f"duty cycle must be strictly between 0 and 1 (got {self.duty})")
        if self.sample_rate is not None and self.sample_rate <= 0:
            raise ValueError(f"sample_rate must be > 0 (got {self.sample_rate})")
        if vdd <= 0:
            raise ValueError(f"vdd must be > 0 (got {vdd})")

        return SignalConfig(
            wave=wave,
            frequency=float(self.frequency),
            amplitude=float(self.amplitude),
            offset=float(self.offset),
            duty=float(self.duty),
            phase_deg=float(self.phase_deg),
            sample_rate=float(self.sample_rate) if self.sample_rate is not None else None,
        )

    def will_clip(self, vdd: float = DEFAULT_VDD) -> bool:
        if self.wave == "dc":
            return self.offset < 0.0 or self.offset > vdd
        return (self.offset - self.amplitude) < 0.0 or (self.offset + self.amplitude) > vdd


class _DryRunDAC:
    """Software-only stand-in for MCP4725 used with --dry-run."""

    def __init__(self) -> None:
        self._raw_value = 0

    @property
    def raw_value(self) -> int:
        return self._raw_value

    @raw_value.setter
    def raw_value(self, value: int) -> None:
        if not (0 <= value <= DAC_MAX_RAW):
            raise ValueError(f"raw_value must be in 0..{DAC_MAX_RAW}, got {value}")
        self._raw_value = value


def _open_i2c_bus(bus: int) -> Any:
    """Open Linux I2C bus on Raspberry Pi 5 using adafruit-extended-bus or Blinka board.I2C."""
    try:
        from adafruit_extended_bus import ExtendedI2C

        return ExtendedI2C(bus)
    except ImportError:
        if bus != 1:
            raise RuntimeError(
                f"I2C bus {bus} requires 'adafruit-extended-bus'. "
                "Install it with: pip install adafruit-extended-bus"
            ) from None

    try:
        import board

        return board.I2C()
    except ImportError as exc:
        raise RuntimeError(
            "Adafruit CircuitPython I2C libraries not found. "
            "Install dependencies with: pip install -r requirements.txt"
        ) from exc


def _create_mcp4725_dac(bus: int, address: Optional[int]) -> Tuple[Any, int]:
    """Initialize an Adafruit MCP4725 DAC on the given I2C bus and address."""
    try:
        import adafruit_mcp4725
    except ImportError as exc:
        raise RuntimeError(
            "adafruit-circuitpython-mcp4725 is not installed. "
            "Install dependencies with: pip install -r requirements.txt"
        ) from exc

    i2c = _open_i2c_bus(bus)
    candidate_addresses = (address,) if address is not None else DEFAULT_ADDRESSES
    last_error: Optional[Exception] = None

    for addr in candidate_addresses:
        try:
            dac = adafruit_mcp4725.MCP4725(i2c, address=addr)
            return dac, addr
        except (ValueError, OSError) as exc:
            last_error = exc

    tried = ", ".join(f"0x{a:02x}" for a in candidate_addresses)
    raise RuntimeError(
        f"Could not find MCP4725 on I2C bus {bus} at address(es): {tried}. "
        f"Check wiring/pull-ups and run 'i2cdetect -y {bus}' to verify the address."
    ) from last_error


class SignalGenerator:
    """Configurable waveform generator driving an MCP4725 DAC over I2C."""

    def __init__(
        self,
        bus: int = 1,
        address: Optional[int] = None,
        vdd: float = DEFAULT_VDD,
        zero_on_exit: bool = True,
        dry_run: bool = False,
        dac: Optional[Any] = None,
    ) -> None:
        if vdd <= 0:
            raise ValueError(f"vdd must be > 0 (got {vdd})")

        self.bus = bus
        self.vdd = float(vdd)
        self.zero_on_exit = zero_on_exit
        self.dry_run = dry_run

        if dac is not None:
            self._dac = dac
            self.address: Optional[int] = address
        elif dry_run:
            self._dac = _DryRunDAC()
            self.address = address
        else:
            self._dac, self.address = _create_mcp4725_dac(bus=bus, address=address)

        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._config_changed = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._samples_written = 0
        self._config = SignalConfig(
            wave="sine",
            frequency=1.0,
            amplitude=self.vdd / 2.0,
            offset=self.vdd / 2.0,
        ).validate(self.vdd)

    @property
    def config(self) -> SignalConfig:
        with self._lock:
            return self._config

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    @property
    def samples_written(self) -> int:
        return self._samples_written

    def set_voltage(self, voltage: float) -> int:
        """Immediately set the DAC output to a DC voltage (Volts) and return the 12-bit code."""
        raw = voltage_to_raw(voltage, self.vdd)
        self._dac.raw_value = raw
        return raw

    def configure(
        self,
        wave: Optional[str] = None,
        frequency: Optional[float] = None,
        amplitude: Optional[float] = None,
        offset: Optional[float] = None,
        duty: Optional[float] = None,
        phase_deg: Optional[float] = None,
        sample_rate: Optional[float] = None,
        *,
        clear_sample_rate: bool = False,
    ) -> SignalConfig:
        """Update signal parameters. Safe to call before or during background generation."""
        with self._lock:
            cur = self._config
            new_sample_rate = None if clear_sample_rate else (
                cur.sample_rate if sample_rate is None else sample_rate
            )
            updated = SignalConfig(
                wave=cur.wave if wave is None else wave,
                frequency=cur.frequency if frequency is None else frequency,
                amplitude=cur.amplitude if amplitude is None else amplitude,
                offset=cur.offset if offset is None else offset,
                duty=cur.duty if duty is None else duty,
                phase_deg=cur.phase_deg if phase_deg is None else phase_deg,
                sample_rate=new_sample_rate,
            ).validate(self.vdd)
            self._config = updated
            self._config_changed.set()
            return updated

    def _run_loop(self, duration: Optional[float] = None) -> int:
        start_time = time.perf_counter()
        end_time = None if duration is None else start_time + duration
        samples = 0
        next_sample_time: Optional[float] = None
        last_dc_raw: Optional[int] = None

        try:
            while not self._stop_event.is_set():
                now = time.perf_counter()
                if end_time is not None and now >= end_time:
                    break

                if self._config_changed.is_set():
                    self._config_changed.clear()
                    next_sample_time = None
                    last_dc_raw = None

                cfg = self.config

                if cfg.wave == "dc":
                    raw = voltage_to_raw(cfg.offset, self.vdd)
                    if raw != last_dc_raw:
                        self._dac.raw_value = raw
                        last_dc_raw = raw
                        samples += 1
                    wait_s = 0.05 if end_time is None else min(0.05, max(0.0, end_time - time.perf_counter()))
                    if wait_s > 0:
                        self._stop_event.wait(wait_s)
                    continue

                elapsed = now - start_time
                phase = (cfg.frequency * elapsed + cfg.phase_deg / 360.0) % 1.0
                norm = evaluate_waveform(cfg.wave, phase, duty=cfg.duty)
                voltage = cfg.offset + cfg.amplitude * norm
                self._dac.raw_value = voltage_to_raw(voltage, self.vdd)
                samples += 1

                if cfg.sample_rate is not None:
                    period = 1.0 / cfg.sample_rate
                    if next_sample_time is None:
                        next_sample_time = now + period
                    else:
                        next_sample_time += period
                        # Prevent catch-up burst if I2C fell behind target sample rate
                        after_write = time.perf_counter()
                        if next_sample_time < after_write:
                            next_sample_time = after_write + period
                    sleep_s = next_sample_time - time.perf_counter()
                    if sleep_s > 0:
                        if end_time is not None:
                            sleep_s = min(sleep_s, max(0.0, end_time - time.perf_counter()))
                        if sleep_s > 0:
                            time.sleep(sleep_s)
        finally:
            self._samples_written = samples
            if self.zero_on_exit:
                try:
                    self._dac.raw_value = 0
                except Exception:
                    pass

        return samples

    def run(
        self,
        wave: Optional[str] = None,
        frequency: Optional[float] = None,
        amplitude: Optional[float] = None,
        offset: Optional[float] = None,
        duty: Optional[float] = None,
        phase_deg: Optional[float] = None,
        sample_rate: Optional[float] = None,
        duration: Optional[float] = None,
    ) -> int:
        """Run the signal generator in the current thread until duration elapses or Ctrl+C."""
        if duration is not None and duration < 0:
            raise ValueError(f"duration must be >= 0 (got {duration})")

        self.configure(
            wave=wave,
            frequency=frequency,
            amplitude=amplitude,
            offset=offset,
            duty=duty,
            phase_deg=phase_deg,
            sample_rate=sample_rate,
        )
        self._stop_event.clear()
        return self._run_loop(duration=duration)

    def start(
        self,
        wave: Optional[str] = None,
        frequency: Optional[float] = None,
        amplitude: Optional[float] = None,
        offset: Optional[float] = None,
        duty: Optional[float] = None,
        phase_deg: Optional[float] = None,
        sample_rate: Optional[float] = None,
        duration: Optional[float] = None,
    ) -> None:
        """Start signal generation in a background thread."""
        if self.is_running:
            raise RuntimeError("SignalGenerator is already running. Call stop() or configure().")
        if duration is not None and duration < 0:
            raise ValueError(f"duration must be >= 0 (got {duration})")

        self.configure(
            wave=wave,
            frequency=frequency,
            amplitude=amplitude,
            offset=offset,
            duty=duty,
            phase_deg=phase_deg,
            sample_rate=sample_rate,
        )
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._run_loop,
            kwargs={"duration": duration},
            daemon=True,
        )
        self._thread.start()

    def stop(self, timeout: float = 2.0) -> None:
        """Stop background signal generation and wait for the worker thread to exit."""
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=timeout)
            self._thread = None
        elif self.zero_on_exit:
            try:
                self._dac.raw_value = 0
            except Exception:
                pass

    def __enter__(self) -> "SignalGenerator":
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.stop()


def generate_signal(
    wave: str = "sine",
    frequency: float = 1.0,
    amplitude: Optional[float] = None,
    offset: Optional[float] = None,
    duty: float = 0.5,
    phase_deg: float = 0.0,
    duration: Optional[float] = None,
    sample_rate: Optional[float] = None,
    *,
    bus: int = 1,
    address: Optional[int] = None,
    vdd: float = DEFAULT_VDD,
    zero_on_exit: bool = True,
    dry_run: bool = False,
) -> int:
    """Convenience one-liner for student scripts to generate a signal on the MCP4725."""
    gen = SignalGenerator(
        bus=bus,
        address=address,
        vdd=vdd,
        zero_on_exit=zero_on_exit,
        dry_run=dry_run,
    )
    return gen.run(
        wave=wave,
        frequency=frequency,
        amplitude=amplitude,
        offset=offset,
        duty=duty,
        phase_deg=phase_deg,
        sample_rate=sample_rate,
        duration=duration,
    )


def _parse_i2c_address(value: str) -> int:
    try:
        addr = int(value, 0)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"Invalid I2C address '{value}'. Use hex (e.g. 0x62 or 0x60) or decimal."
        ) from exc
    if not (0x03 <= addr <= 0x77):
        raise argparse.ArgumentTypeError(
            f"I2C address 0x{addr:02x} is out of valid 7-bit range (0x03..0x77)."
        )
    return addr


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="MCP4725 I2C DAC signal generator for Raspberry Pi 5.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "-w",
        "--wave",
        choices=SUPPORTED_WAVES,
        default="sine",
        help="Waveform shape to output.",
    )
    parser.add_argument(
        "-f",
        "--freq",
        "--frequency",
        dest="frequency",
        type=float,
        default=1.0,
        help="Signal frequency in Hz (ignored for 'dc').",
    )
    parser.add_argument(
        "-a",
        "--amp",
        "--amplitude",
        dest="amplitude",
        type=float,
        default=None,
        help="Peak amplitude in Volts (defaults to vdd / 2 for full-scale swing).",
    )
    parser.add_argument(
        "-o",
        "--offset",
        type=float,
        default=None,
        help="DC offset in Volts (defaults to vdd / 2; sets output voltage for 'dc').",
    )
    parser.add_argument(
        "--vdd",
        type=float,
        default=DEFAULT_VDD,
        help="DAC reference/supply voltage in Volts.",
    )
    parser.add_argument(
        "--duty",
        type=float,
        default=0.5,
        help="Square wave duty cycle between 0 and 1.",
    )
    parser.add_argument(
        "--phase",
        type=float,
        default=0.0,
        help="Initial phase offset in degrees.",
    )
    parser.add_argument(
        "-d",
        "--duration",
        type=float,
        default=None,
        help="Run time in seconds (omit to run until Ctrl+C).",
    )
    parser.add_argument(
        "-r",
        "--sample-rate",
        type=float,
        default=None,
        help="Optional cap on DAC update rate in Hz (omit for maximum I2C speed).",
    )
    parser.add_argument(
        "--bus",
        type=int,
        default=1,
        help="Linux I2C bus number (e.g. 1 for /dev/i2c-1, 2 for /dev/i2c-2).",
    )
    parser.add_argument(
        "--address",
        type=_parse_i2c_address,
        default=None,
        help="MCP4725 I2C address (e.g. 0x62 or 0x60). Auto-detects 0x62 then 0x60 if omitted.",
    )
    parser.add_argument(
        "--no-zero-on-exit",
        action="store_true",
        help="Leave the DAC at its last voltage on exit instead of resetting to 0V.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run without I2C hardware to test configuration and timing.",
    )
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        gen = SignalGenerator(
            bus=args.bus,
            address=args.address,
            vdd=args.vdd,
            zero_on_exit=not args.no_zero_on_exit,
            dry_run=args.dry_run,
        )
        cfg = gen.configure(
            wave=args.wave,
            frequency=args.frequency,
            amplitude=args.amplitude,
            offset=args.offset,
            duty=args.duty,
            phase_deg=args.phase,
            sample_rate=args.sample_rate,
        )
    except (ValueError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    target = "dry-run" if args.dry_run else f"/dev/i2c-{args.bus} @ 0x{gen.address:02x}"
    print(f"MCP4725 Signal Generator ({target}, Vdd={gen.vdd:.2f}V)")
    if cfg.wave == "dc":
        print(f"  Wave: dc | Output: {max(0.0, min(gen.vdd, cfg.offset)):.3f}V")
    else:
        vmin = max(0.0, cfg.offset - cfg.amplitude)
        vmax = min(gen.vdd, cfg.offset + cfg.amplitude)
        extra = f" | Duty: {cfg.duty * 100:.1f}%" if cfg.wave == "square" else ""
        rate_str = f"{cfg.sample_rate:.1f} Hz" if cfg.sample_rate else "max I2C speed"
        print(
            f"  Wave: {cfg.wave} | Freq: {cfg.frequency} Hz | "
            f"Amp: {cfg.amplitude:.3f}V | Offset: {cfg.offset:.3f}V "
            f"(range {vmin:.2f}V..{vmax:.2f}V){extra} | Rate: {rate_str}"
        )
    if cfg.will_clip(gen.vdd):
        print(
            f"  Warning: offset +/- amplitude exceeds [0.00V, {gen.vdd:.2f}V]; "
            "output will be clamped to DAC limits."
        )
    print("Press Ctrl+C to stop.")

    t0 = time.perf_counter()
    samples = 0
    try:
        samples = gen.run(duration=args.duration)
    except KeyboardInterrupt:
        samples = gen.samples_written
    elapsed = max(1e-9, time.perf_counter() - t0)
    rate_info = f" (~{samples / elapsed:.0f} samples/s)" if cfg.wave != "dc" and samples > 1 else ""
    print(f"\nStopped after {elapsed:.2f}s ({samples} DAC writes{rate_info}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
