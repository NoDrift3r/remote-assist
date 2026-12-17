import os
import sys
 
from adb_shell.auth.keygen import keygen
from androidtv import setup
 
# This file is how the Fire TV recognizes your Mac. It's created once.
KEY_PATH = os.path.expanduser("~/.firetv_adbkey")
 
 
def main():
    if len(sys.argv) != 2:
        print("Usage: python3 bridge_test.py <fire-tv-ip>")
        sys.exit(1)
 
    host = sys.argv[1]
 
    if not os.path.isfile(KEY_PATH):
       keygen(KEY_PATH)
        print("Created a new key file at", KEY_PATH)
 
    print("Connecting to", host, "...")
    print("If this is the first time, look at your TV: approve the")
    print("'Allow USB debugging?' prompt and tick 'Always allow'.")
 
    tv = setup(host, 5555, adbkey=KEY_PATH, device_class="firetv")
 
    if not tv.available:
        print("Could not connect. Check the IP address, that ADB debugging is ON,")
        print("and that your Mac and the Fire TV are on the same WiFi.")
        sys.exit(1)
 
    print("Connected!")
 
    commands = {
        "up": tv.up,
        "down": tv.down,
        "left": tv.left,
        "right": tv.right,
        "select": tv.enter,
        "back": tv.back,
        "home": tv.home,
        "menu": tv.menu,
        "playpause": tv.media_play_pause,
        "rewind": tv.media_previous_track,
        "forward": tv.media_next_track,
        "volup": tv.volume_up,
        "voldown": tv.volume_down,
        "mute": tv.mute_volume,
        "wake": tv.turn_on,
        "sleep": tv.turn_off,
    }
 
    print("Commands:", ", ".join(commands), ", quit")
 
    while True:
        choice = input("> ").strip().lower()
        if choice in ("quit", "exit", "q"):
            break
        action = commands.get(choice)
        if action is None:
            print("Unknown command.")
            continue
        action()
        print("sent:", choice)
 
 
if __name__ == "__main__":
    main()