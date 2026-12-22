import keyboard

print("Listening for keyboard input...")

keyboard.on_press(
    lambda event: print(f"Pressed: {event.name}")
)

keyboard.wait("esc")