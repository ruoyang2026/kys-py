import base64
import json
import os
import queue
import subprocess
import sys
import threading
import time

EXE = r"E:\ai-ad\gamer\kys-cpp-4in1\bin\kys.exe"
GAME = r"E:\ai-ad\gamer\kys-cpp-4in1\game"


class Client:
    def __init__(self, exe=EXE, game=GAME):
        self.proc = subprocess.Popen(
            [exe, game, "--mcp-stdio"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, encoding="utf-8", bufsize=1,
            cwd=os.path.dirname(exe),
        )
        self.lines = queue.Queue()
        threading.Thread(target=self._reader, daemon=True).start()
        self.next_id = 1

    def _reader(self):
        for line in self.proc.stdout:
            line = line.strip()
            if line:
                self.lines.put(line)

    def send(self, method, params=None, notify=False):
        msg = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            msg["params"] = params
        if not notify:
            msg["id"] = self.next_id
            self.next_id += 1
        self.proc.stdin.write(json.dumps(msg) + "\n")
        self.proc.stdin.flush()
        return msg.get("id")

    def wait(self, msg_id, timeout=30):
        end = time.time() + timeout
        while time.time() < end:
            try:
                line = self.lines.get(timeout=0.5)
            except queue.Empty:
                continue
            try:
                obj = json.loads(line)
            except Exception:
                continue
            if obj.get("id") == msg_id:
                return obj
        raise TimeoutError(f"no reply for id {msg_id}")

    def call(self, name, args=None, timeout=30):
        msg_id = self.send("tools/call", {"name": name, "arguments": args or {}})
        return self.wait(msg_id, timeout)

    def close(self):
        try:
            self.proc.stdin.close()
        except Exception:
            pass
        try:
            self.proc.wait(timeout=5)
        except Exception:
            self.proc.kill()


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "out/title_cpp.png"
    wait = float(sys.argv[2]) if len(sys.argv) > 2 else 4.0
    c = Client()
    try:
        init_id = c.send("initialize", {
            "protocolVersion": "2025-06-18",
            "capabilities": {},
            "clientInfo": {"name": "shot", "version": "0.1"},
        })
        print(c.wait(init_id, 30).get("result", {}).get("protocolVersion"))
        c.send("notifications/initialized", notify=True)
        time.sleep(wait)
        print(json.dumps(c.call("get_game_state")["result"].get("content"), ensure_ascii=False)[:300])
        res = c.call("capture_screen")
        for item in res["result"]["content"]:
            if item.get("type") == "image":
                data = base64.b64decode(item["data"])
                with open(out, "wb") as f:
                    f.write(data)
                print("saved", out, len(data))
                return 0
        print(json.dumps(res)[:500])
        return 1
    finally:
        c.close()


if __name__ == "__main__":
    raise SystemExit(main())
