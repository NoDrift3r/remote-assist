import os
import sys

from androidtv import setup

# Lists the apps on your Fire TV whose names look like streaming apps, so you
# can see their exact package names.
# Usage: python3 find_apps.py <fire-tv-ip>

KEY_PATH = os.path.expanduser("~/.firetv_adbkey")
WORDS = ("netflix", "youtube", "video", "avod", "firebat", "disney", "hulu")


def main():
    if len(sys.argv) != 2:
        print("Usage: python3 find_apps.py <fire-tv-ip>")
        sys.exit(1)

    tv = setup(sys.argv[1], 5555, adbkey=KEY_PATH, device_class="firetv")
    if not tv.available:
        print("Could not connect. Is the TV awake and ADB debugging on?")
        sys.exit(1)

    output = tv.adb_shell("pm list packages") or ""
    for line in sorted(output.split()):
        name = line.replace("package:", "")
        if any(word in name.lower() for word in WORDS):
            print(name)


if __name__ == "__main__":
    main()
