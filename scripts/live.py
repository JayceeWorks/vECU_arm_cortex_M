"""Serve a local page that animates a firmware run from Renode's event stream."""
import json
import re
import subprocess
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PAGE = Path(__file__).with_name("live.html")
# "EV function time", "WR time value" or "TK time tick-count"; times in us.
CALL = re.compile(r"^EV (\w+) ([\d.]+)\s*$")
NUMBERS = re.compile(r"^(WR|TK) ([\d.]+) (\d+)\s*$")


class Recorder:
    """Collects events printed by the Renode hooks; safe to read while running."""

    def __init__(self, example, led_pin):
        self.example, self.led_pin = example, led_pin
        self.lock = threading.Lock()
        self.events, self.ticks, self.now, self.done = [], 0, 0.0, False

    def feed(self, line):
        call, numbers = CALL.match(line), NUMBERS.match(line)
        with self.lock:
            if call:
                self.now = float(call[2])
                self.events.append([self.now, "call", call[1]])
            elif numbers:
                # Lines come from two output paths, so they can arrive out of order.
                time_us, value = float(numbers[2]), int(numbers[3])
                self.now = max(self.now, time_us)
                if numbers[1] == "TK":
                    self.ticks = value
                elif self.example == "systick-led":
                    self.events.append([time_us, "led", value >> self.led_pin & 1])
                else:
                    self.events.append([time_us, "byte", value])

    def finish(self):
        with self.lock:
            self.done = True

    def since(self, index):
        with self.lock:
            return {"example": self.example, "events": self.events[index:],
                    "ticks": self.ticks, "now": self.now, "done": self.done}


def make_handler(recorder):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/":
                body = PAGE.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            elif self.path == "/events":
                self.stream()
            else:
                self.send_error(404)

        def stream(self):
            """Server-sent events. Starts from the beginning so a reload works."""
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            index = 0
            try:
                while True:
                    update = recorder.since(index)
                    index += len(update["events"])
                    self.wfile.write(f"data: {json.dumps(update)}\n\n".encode())
                    self.wfile.flush()
                    if update["done"]:
                        return
                    time.sleep(0.04)
            except OSError:
                pass  # The browser tab was closed.

        def log_message(self, *args):
            pass

    return Handler


def serve(renode_args, cwd, recorder, port=0, open_browser=True):
    """Run Renode and serve the page until Ctrl+C."""
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(recorder))
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}/"
    print(f"Live view: {url}\nPress Ctrl+C to stop.", flush=True)
    if open_browser:
        webbrowser.open(url)
    process = subprocess.Popen([str(a) for a in renode_args], cwd=cwd,
                               stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True, errors="replace")
    try:
        for line in process.stdout:
            recorder.feed(line)
        code = process.wait()
        recorder.finish()
        print("Run finished. The page stays available until Ctrl+C.", flush=True)
        if code:
            print(f"Renode exited with {code}", flush=True)
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("Stopped")
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
        server.shutdown()
        server.server_close()
