#!/usr/bin/env python3
"""Unit tests for signal_generator.py (runs without physical MCP4725 hardware)."""

from __future__ import annotations

import math
import time
import unittest

from signal_generator import (
    DAC_MAX_RAW,
    SignalGenerator,
    evaluate_waveform,
    main,
    voltage_to_raw,
)


class RecordingDAC:
    """In-memory fake MCP4725 that records every 12-bit write."""

    def __init__(self) -> None:
        self.writes: list[int] = []
        self._raw_value = 0

    @property
    def raw_value(self) -> int:
        return self._raw_value

    @raw_value.setter
    def raw_value(self, value: int) -> None:
        assert 0 <= value <= DAC_MAX_RAW
        self._raw_value = value
        self.writes.append(value)


class WaveformMathTests(unittest.TestCase):
    def test_sine_key_points(self) -> None:
        self.assertAlmostEqual(evaluate_waveform("sine", 0.0), 0.0, places=6)
        self.assertAlmostEqual(evaluate_waveform("sine", 0.25), 1.0, places=6)
        self.assertAlmostEqual(evaluate_waveform("sine", 0.5), 0.0, places=6)
        self.assertAlmostEqual(evaluate_waveform("sine", 0.75), -1.0, places=6)

    def test_square_duty_cycle(self) -> None:
        self.assertEqual(evaluate_waveform("square", 0.0, duty=0.25), 1.0)
        self.assertEqual(evaluate_waveform("square", 0.24, duty=0.25), 1.0)
        self.assertEqual(evaluate_waveform("square", 0.25, duty=0.25), -1.0)
        self.assertEqual(evaluate_waveform("square", 0.99, duty=0.25), -1.0)

    def test_triangle_key_points(self) -> None:
        self.assertAlmostEqual(evaluate_waveform("triangle", 0.0), 0.0, places=6)
        self.assertAlmostEqual(evaluate_waveform("triangle", 0.25), 1.0, places=6)
        self.assertAlmostEqual(evaluate_waveform("triangle", 0.5), 0.0, places=6)
        self.assertAlmostEqual(evaluate_waveform("triangle", 0.75), -1.0, places=6)

    def test_sawtooth_ramp(self) -> None:
        self.assertAlmostEqual(evaluate_waveform("sawtooth", 0.0), -1.0, places=6)
        self.assertAlmostEqual(evaluate_waveform("sawtooth", 0.5), 0.0, places=6)
        self.assertAlmostEqual(evaluate_waveform("sawtooth", 0.999), 0.998, places=3)

    def test_dc_is_zero_offset_delta(self) -> None:
        self.assertEqual(evaluate_waveform("dc", 0.37), 0.0)

    def test_voltage_to_raw_clamping(self) -> None:
        self.assertEqual(voltage_to_raw(-1.0, 3.3), 0)
        self.assertEqual(voltage_to_raw(0.0, 3.3), 0)
        self.assertEqual(voltage_to_raw(1.65, 3.3), 2048)
        self.assertEqual(voltage_to_raw(3.3, 3.3), 4095)
        self.assertEqual(voltage_to_raw(5.0, 3.3), 4095)


class SignalGeneratorTests(unittest.TestCase):
    def test_sine_run_spans_full_range_and_zeroes_on_exit(self) -> None:
        dac = RecordingDAC()
        gen = SignalGenerator(dac=dac, vdd=3.3, zero_on_exit=True)
        samples = gen.run(wave="sine", frequency=20.0, duration=0.12, sample_rate=1000.0)

        self.assertGreater(samples, 20)
        # Last write is the zero_on_exit reset
        self.assertEqual(dac.writes[-1], 0)
        wave_writes = dac.writes[:-1]
        self.assertGreater(max(wave_writes), 3800)
        self.assertLess(min(wave_writes), 300)

    def test_dc_writes_once_and_respects_no_zero(self) -> None:
        dac = RecordingDAC()
        gen = SignalGenerator(dac=dac, vdd=3.3, zero_on_exit=False)
        samples = gen.run(wave="dc", offset=1.65, duration=0.06)

        self.assertEqual(samples, 1)
        self.assertEqual(dac.writes, [2048])

    def test_background_start_and_live_reconfigure(self) -> None:
        dac = RecordingDAC()
        with SignalGenerator(dac=dac, vdd=3.3, zero_on_exit=True) as gen:
            gen.start(wave="square", frequency=25.0, amplitude=1.65, offset=1.65, sample_rate=500.0)
            time.sleep(0.06)
            gen.configure(wave="dc", offset=3.3)
            time.sleep(0.06)
            self.assertTrue(gen.is_running)

        self.assertFalse(gen.is_running)
        self.assertIn(4095, dac.writes)
        self.assertEqual(dac.writes[-1], 0)

    def test_invalid_configs_raise(self) -> None:
        dac = RecordingDAC()
        gen = SignalGenerator(dac=dac)
        with self.assertRaises(ValueError):
            gen.configure(wave="unknown")
        with self.assertRaises(ValueError):
            gen.configure(wave="sine", frequency=0)
        with self.assertRaises(ValueError):
            gen.configure(duty=1.0)
        with self.assertRaises(ValueError):
            gen.configure(amplitude=-0.5)

    def test_cli_dry_run(self) -> None:
        rc = main(["--dry-run", "--wave", "triangle", "--freq", "10", "--duration", "0.05", "--sample-rate", "500"])
        self.assertEqual(rc, 0)

    def test_cli_invalid_freq_returns_error(self) -> None:
        rc = main(["--dry-run", "--wave", "sine", "--freq", "0"])
        self.assertEqual(rc, 1)


if __name__ == "__main__":
    unittest.main()
