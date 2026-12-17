import argparse
import asyncio
import json
 
import websockets
 
 
async def reader(ws):
    async for raw in ws:
        print("\n<-", raw)
        print("> ", end="", flush=True)
 
 
async def main(args):
    async with websockets.connect(args.relay) as ws:
        await ws.send(json.dumps({"type": "hello", "role": "phone", "token": args.token}))
        listener = asyncio.create_task(reader(ws))
        loop = asyncio.get_running_loop()
 
        while True:
            line = await loop.run_in_executor(None, input, "> ")
            key = line.strip()
            if key in ("quit", "exit", "q"):
                break
            if key:
                await ws.send(json.dumps({"type": "key", "key": key}))
 
        listener.cancel()
 
 
if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--relay", default="ws://localhost:8765")
    parser.add_argument("--token", required=True)
    asyncio.run(main(parser.parse_args()))