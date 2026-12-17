import asyncio
import json
 
import websockets
 
PORT = 8765
 
# token -> {"bridge": websocket or None, "phones": set of websockets}
rooms = {}
 
 
def room_for(token):
    return rooms.setdefault(token, {"bridge": None, "phones": set()})
 
 
async def send(ws, payload):
    try:
        await ws.send(json.dumps(payload))
    except Exception:
        pass
 
 
async def handler(ws, path=None):
    room = None
    role = None
    try:
        raw = await asyncio.wait_for(ws.recv(), timeout=10)
        hello = json.loads(raw)
        role = hello.get("role")
        token = hello.get("token")
 
        if hello.get("type") != "hello" or role not in ("bridge", "phone") or not token:
            await send(ws, {"type": "error", "message": "bad hello"})
            return
 
        room = room_for(token)
 
        if role == "bridge":
            room["bridge"] = ws
            print("bridge connected")
            for phone in list(room["phones"]):
                await send(phone, {"type": "status", "bridge_online": True})
        else:
            room["phones"].add(ws)
            print("phone connected")
            await send(ws, {"type": "status", "bridge_online": room["bridge"] is not None})
 
        async for raw in ws:
            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                continue
 
            if role == "phone":
                bridge = room["bridge"]
                if bridge is None:
                    await send(ws, {"type": "error", "message": "bridge offline"})
                else:
                    await send(bridge, msg)
            else:
                for phone in list(room["phones"]):
                    await send(phone, msg)
 
    except (asyncio.TimeoutError, json.JSONDecodeError, websockets.ConnectionClosed):
        pass
    finally:
        if room is not None:
            if role == "bridge" and room["bridge"] is ws:
                room["bridge"] = None
                print("bridge disconnected")
                for phone in list(room["phones"]):
                    await send(phone, {"type": "status", "bridge_online": False})
            elif role == "phone":
                room["phones"].discard(ws)
                print("phone disconnected")
 
 
async def main():
    async with websockets.serve(handler, "0.0.0.0", PORT):
        print("Relay listening on port", PORT)
        await asyncio.Future()
 
 
if __name__ == "__main__":
    asyncio.run(main())
 