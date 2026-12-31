"""Serve a local page that animates a firmware run from Renode's event stream."""
import json
import queue
import re
import subprocess
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PAGE = Path(__file__).with_name("live.html")
# "EV function time", or a tag, time and value; times in us. Matched anywhere in a line,
# because an interactive Renode can print its prompt, echo or replies on the same line.
CALL = re.compile(r"EV ([A-Za-z]\w*) ([\d.]+)")
NUMBERS = re.compile(r"(WR|TK|RD|LED) ([\d.]+) (\d+)")
CLOCK = re.compile(r"Elapsed Virtual Time: (\d+):(\d+):([\d.]+)")
MAX_INPUT = 100  # Characters per line sent from the page.


class Recorder:
    """Collects events printed by the Renode hooks; safe to read while running."""

    def __init__(self, example, led_pin):
        self.example, self.led_pin = example, led_pin
        self.lock = threading.Lock()
        self.events, self.ticks, self.now, self.done = [], 0, 0.0, False
        self.ready = threading.Event()  # Set when the firmware finishes its first line.

    def feed(self, line):
        with self.lock:
            for call in CALL.finditer(line):
                self.add_call(call[1], float(call[2]))
            for numbers in NUMBERS.finditer(line):
                self.add_value(numbers[1], float(numbers[2]), int(numbers[3]))
            clock = CLOCK.search(line)
            if clock:
                hours, minutes, seconds = (float(part) for part in clock.groups())
                self.now = max(self.now, ((hours * 60 + minutes) * 60 + seconds) * 1e6)

    def add_call(self, name, time_us):
        if self.example != "uart-command":
            self.now = time_us
            self.events.append([time_us, "call", name])
        elif name == "UART0_IRQHandler":
            self.events.append([time_us, "irq", 0])

    def add_value(self, tag, time_us, value):
        # Lines come from two output paths, so they can arrive out of order.
        self.now = max(self.now, time_us)
        if tag == "TK":
            self.ticks = value
        elif tag == "LED" or self.example == "systick-led":
            self.events.append([time_us, "led", value >> self.led_pin & 1])
        elif self.example == "uart-command":
            self.events.append([time_us, "in" if tag == "RD" else "out", value])
            if tag == "WR" and value == 10:
                self.ready.set()
        else:
            self.events.append([time_us, "byte", value])

    def finish(self):
        with self.lock:
            self.done = True

    def since(self, index):
        with self.lock:
            return {"example": self.example, "events": self.events[index:],
                    "ticks": self.ticks, "now": self.now, "done": self.done}


class Typist:
    """Types the page's input into UART0 through Renode's monitor, one byte at a time."""

    GAP = 0.08  # Seconds between bytes, slow enough to watch.

    def __init__(self, recorder, seconds):
        self.recorder, self.seconds = recorder, seconds
        self.bytes = queue.Queue()

    def submit(self, text):
        """Queue a line. Only printable ASCII is accepted, and never monitor commands."""
        if not isinstance(text, str) or not re.fullmatch(r"[ -~]{1,%d}" % MAX_INPUT, text):
            return 400
        if self.recorder.done or self.bytes.qsize() > 2 * MAX_INPUT:
            return 409
        for byte in text.encode() + b"\r":
            self.bytes.put(byte)
        return 204

    def run(self, stdin):
        def send(command):
            stdin.write(command + "\n")
            stdin.flush()

        try:
            if not self.recorder.ready.wait(60):
                print("The firmware did not start within 60 s", flush=True)
            else:
                stop = time.monotonic() + self.seconds
                while time.monotonic() < stop:
                    try:
                        send(f"uart0 WriteChar {self.bytes.get_nowait():#x}")
                        time.sleep(self.GAP / 2)  # Keep the clock reply clear of the hooks'.
                    except queue.Empty:
                        pass
                    send("machine ElapsedVirtualTime")
                    time.sleep(self.GAP / 2)
            send("quit")
        except (OSError, ValueError):
            pass  # Renode has exited.


def make_handler(recorder, typist=None):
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

        def do_POST(self):
            # Refuse other web sites: JSON forces a CORS preflight, which is never granted,
            # and the Host check stops DNS rebinding.
            port = self.server.server_port
            length = self.headers.get("Content-Length", "")
            length = int(length) if length.isdecimal() else 0
            # Read the body even if it is refused: closing with unread data can reset the
            # connection before the browser sees the answer.
            body = self.rfile.read(min(length, 65536))
            if self.path != "/input" or typist is None:
                status = 404
            elif (self.headers.get("Host") not in (f"127.0.0.1:{port}", f"localhost:{port}")
                  or self.headers.get("Content-Type") != "application/json"):
                status = 403
            elif not 0 < length <= 1000:
                status = 400
            else:
                try:
                    status = typist.submit(json.loads(body))
                except ValueError:
                    status = 400
            self.send_response(status)
            self.send_header("Content-Length", "0")
            self.end_headers()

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


def serve(renode_args, cwd, recorder, port=0, open_browser=True, typist=None):
    """Run Renode and serve the page until Ctrl+C. A typist controls Renode's stdin."""
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(recorder, typist))
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}/"
    print(f"Live view: {url}\nPress Ctrl+C to stop.", flush=True)
    if open_browser:
        webbrowser.open(url)
    process = subprocess.Popen([str(a) for a in renode_args], cwd=cwd,
                               stdin=subprocess.PIPE if typist else subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               text=True, errors="replace")
    if typist:
        process.stdin.reconfigure(newline="\n")  # CR LF would count as Enter twice.
        threading.Thread(target=typist.run, args=(process.stdin,), daemon=True).start()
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
