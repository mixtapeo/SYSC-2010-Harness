#!/usr/bin/env python3
import signal
from gpiozero import Button

# On Raspberry Pi 5, we specify the GPIO number (BCM), not the physical pin number.
# GPIO 23 is physically located on Pin 16.
BUTTON_PIN = 23

# Initialize the button.
# pull_up=True uses the Pi's internal resistor so you don't need an external one.
button = Button(BUTTON_PIN, pull_up=True)

def button_pressed():
    print("Button was pressed!")

def button_released():
    print("Button was released!")

# Assign the callback functions to the button events
button.when_pressed = button_pressed
button.when_released = button_released

print(f"Monitoring button on GPIO {BUTTON_PIN} (Pin 16). Press Ctrl+C to exit.")

# Keep the program running cleanly using the signal library
signal.pause()