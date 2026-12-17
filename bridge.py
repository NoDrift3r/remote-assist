

 
import argparse
import asyncio
import json
import os
 
import websockets
from adb_shell.auth.keygen import keygen
from androidtv import setup
 
KEY_PATH = os.path.expanduser("~/.firetv_adbkey")
 
 
def connect_tv(host):
    if not os.path.isfile(KEY_PATH):
        keygen(KEY_PATH)
    tv = setup(host, 5555, adbkey=KEY_PATH, device_class="firetv")
    return tv if tv.available else None
 
 
def ensure_tv(tv, host):
    """Return a connected TV object, reconnecting if the TV was asleep."""
    if tv is not None and tv.available:
        return tv
    try:
        return connect_tv(host)
    except Exception as error:
        print("TV connection failed:", error)
        return None
 
 
def build_commands(tv):
    # Only these keys are allowed. Anything else a phone sends is ignored.
    return {
        "up": tv.up,
        "down": tv.down,
        "left": tv.left,
        "right": tv.right,
        "select": tv.enter,
        "back": tv.back,
        "home": tv.home,
        "menu": tv.menu,
        "playPause": tv.media_play_pause,
        "rewind": tv.media_previous_track,
        "fastForward": tv.media_next_track,
        "volumeUp": tv.volume_up,
        "volumeDown": tv.volume_down,
        "mute": tv.mute_volume,
        "power": tv.turn_off,
        "wake": tv.turn_on,
    }
 
 
# Launch support. Each app lists package names to try, in order; the bridge
# uses the first one that is actually installed on your Fire TV. Run
# find_apps.py to see the real names on your TV and put the right one first.
APPS = {
    "netflix": ["com.netflix.ninja"],
    "youtube": ["com.amazon.firetv.youtube", "com.google.android.youtube.tv"],
    "prime": ["com.amazon.avod", "com.amazon.amazonvideo.livingroom", "com.amazon.firebat"],
    "disney": ["com.disney.disneyplus"],
}


def launch_app(tv, name):
    """Launch an app by short name. Returns False if it isn't installed."""
    candidates = APPS.get(name)
    if not candidates:
        return False
    installed = (tv.adb_shell("pm list packages") or "").split()
    for package in candidates:
        if "package:" + package not in installed:
            continue
        # Fire TV apps are usually started with the LEANBACK launcher category.
        for category in ("android.intent.category.LEANBACK_LAUNCHER",
                         "android.intent.category.LAUNCHER"):
            output = tv.adb_shell("monkey -p %s -c %s 1" % (package, category)) or ""
            if "Events injected: 1" in output:
                return True
    return False


def parse_tvs(values):
    """Turn ["living=1.2.3.4", "bedroom=1.2.3.5"] into {"living": "1.2.3.4", ...}.
    A plain address with no name is called "tv"."""
    hosts = {}
    for value in values:
        name, separator, host = value.partition("=")
        if not separator:
            name, host = "tv", value
        hosts[name] = host
    return hosts


async def run(args):
    loop = asyncio.get_running_loop()
    hosts = parse_tvs(args.tv)   # name -> IP address
    current = next(iter(hosts))  # the first TV listed is the default
    tvs = {}                     # name -> connected TV object (or None)
 
    while True:
        try:
            print("Connecting to relay...")
            async with websockets.connect(args.relay) as ws:
                hello = {"type": "hello", "role": "bridge", "token": args.token}
                await ws.send(json.dumps(hello))
                print("Connected to relay. Waiting for commands.")
 
                async for raw in ws:
                    try:
                        msg = json.loads(raw)
                    except json.JSONDecodeError:
                        continue
                    if msg.get("type") == "select":
                        name = msg.get("tv")
                        if name in hosts:
                            current = name
                            print("selected TV:", name, hosts[name])
                            await ws.send(json.dumps({"type": "selected", "tv": name}))
                        else:
                            print("Unknown TV:", name)
                            await ws.send(json.dumps({"type": "error", "message": "unknown tv"}))
                        continue
                    if msg.get("type") not in ("key", "launch"):
                        continue
 
                    key = msg.get("key") or msg.get("app")
 
                    tv = await loop.run_in_executor(None, ensure_tv, tvs.get(current), hosts[current])
                    tvs[current] = tv
                    if tv is None:
                        await ws.send(json.dumps({"type": "status", "tv_online": False}))
                        print("TV unreachable, skipped:", key)
                        continue
 
                    if msg.get("type") == "launch":
                        try:
                            opened = await loop.run_in_executor(None, launch_app, tv, key)
                        except Exception as error:
                            print("Launch failed:", error)
                            tvs[current] = None
                            continue
                        if opened:
                            print("launched:", key)
                            await ws.send(json.dumps({"type": "ack", "key": key}))
                        else:
                            print("App not installed or unknown:", key)
                        continue

                    action = build_commands(tv).get(key)
                    if action is None:
                        print("Ignored unknown key:", key)
                        continue
 
                    try:
                        await loop.run_in_executor(None, action)
                        print("sent:", key)
                        await ws.send(json.dumps({"type": "ack", "key": key}))
                    except Exception as error:
                        print("Command failed:", error)
                        tvs[current] = None
 
        except (OSError, websockets.ConnectionClosed) as error:
            print("Relay connection lost:", error)
 
        await asyncio.sleep(3)
 
 
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--tv", required=True, action="append",
                        help="Fire TV IP address. For several TVs use name=ip, e.g. --tv living=192.168.1.81 --tv bedroom=192.168.1.90")
    parser.add_argument("--relay", default="ws://localhost:8765")
    parser.add_argument("--token", required=True)
    asyncio.run(run(parser.parse_args()))
 
 
if __name__ == "__main__":
    main()
