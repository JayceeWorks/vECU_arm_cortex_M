import copy
import http.client
import json
import sys
import threading
import unittest
import xml.etree.ElementTree as ElementTree
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import lab
from live import Recorder, Typist, make_handler
from timing_svg import Panel, render


class BoardConsistency(unittest.TestCase):
    def setUp(self):
        self.config = lab.load_config()
        self.repl = (lab.BOARD / "platform.repl").read_text()
        self.linker = (lab.EXAMPLES_DIR / "uart-hello" / "linker" / "cortexm4.ld").read_text()
        self.header = (lab.EXAMPLES_DIR / "uart-hello" / "include" / "board.h").read_text()

    def problems(self, **changes):
        files = {"config": self.config, "repl_text": self.repl,
                 "linker_text": self.linker, "header_text": self.header, **changes}
        return lab.board_mismatches(**files)

    def assert_detected(self, field, old, new):
        text = {"repl_text": self.repl, "linker_text": self.linker,
                "header_text": self.header}[field]
        self.assertIn(old, text)
        self.assertTrue(self.problems(**{field: text.replace(old, new)}))

    def test_repository_files_agree(self):
        self.assertEqual(self.problems(), [])

    def test_each_kind_of_drift_is_detected(self):
        for case in [
            ("repl_text", "0x40001000", "0x40003000"),
            ("repl_text", "nvic@0", "nvic@1"),
            ("repl_text", "0x00020000", "0x00010000"),
            ("repl_text", "systickFrequency: 80000000", "systickFrequency: 72000000"),
            ("repl_text", "UART.PL011", "UART.STM32_UART"),
            ("repl_text", "+0x1000>", "+0x400>"),
            ("repl_text", "5 -> led0", "6 -> led0"),
            ("header_text", "LED0_PIN     5u", "LED0_PIN     6u"),
            ("linker_text", "128K", "64K"),
            ("linker_text", "512K", "1M"),
            ("header_text", "80000000u", "72000000u"),
            ("header_text", "0x40001000u", "0x40003000u"),
        ]:
            with self.subTest(case=case):
                self.assert_detected(*case)

    def test_reserved_peripheral_must_not_be_simulated(self):
        repl = self.repl + "\ntimer0: Timers.ARM_SP804_Timer @ sysbus 0x40002000\n"
        self.assertTrue(any("reserved" in p for p in self.problems(repl_text=repl)))

    def test_overlap_is_detected(self):
        config = copy.deepcopy(self.config)
        config["peripherals"]["timer0"]["base"] = 0x40001800
        self.assertTrue(any("overlaps" in p for p in self.problems(config=config)))


class LedObservation(unittest.TestCase):
    def test_log_parsing(self):
        log = ("SAMPLE\n[13:52:46.3071] [INFO] vcm4: Machine paused.\nFalse\n0x0000000A\n"
               "[13:52:46.3263] [NOISY] gpioa.led0: LED state changed to True\n"
               "SAMPLE\nTrue\n0x000001FE\n")
        self.assertEqual(lab.parse_led_log(log), ([(False, 10), (True, 510)], 1))

    def test_expected_behaviour(self):
        self.assertEqual(lab.led_behaviour(500), {
            "states": [False, False, True, True, False, False, True, True, False],
            "transitions": 4})


class CommandObservation(unittest.TestCase):
    def test_typed_bytes_are_paced_and_bursts_are_not(self):
        paced, burst = lab.type_commands("ab"), lab.type_commands("ab", burst=True)
        self.assertEqual([c for c in paced if "WriteChar" in c],
                         ["uart0 WriteChar 0x61", "uart0 WriteChar 0x62"])
        self.assertEqual((len(paced), len(burst)), (5, 3))

    def test_expected_interrupts_accumulate(self):
        counts = lab.command_behaviour()["interrupts"]
        self.assertEqual(counts[:3], [7, 14, 22])
        burst = [step[1] for step in lab.COMMAND_STEPS].index(True)
        self.assertEqual(counts[burst] - counts[burst - 1], 1)


class TimingDiagram(unittest.TestCase):
    def test_level_draws_only_real_edges_in_range(self):
        panel = Panel("p", 0, 100, 50, "ms")
        panel.level("LED", [(0, 0), (10, 0), (50, 1), (200, 0)])
        path = panel.lanes[0][1](0)
        self.assertEqual(path.count("V"), 1)
        self.assertIn(f"H{panel.x(50):.1f}V0", path)

    def test_events_outside_the_panel_are_dropped(self):
        panel = Panel("p", 10, 20, 5, "ms")
        panel.events("IRQ", [5, 9.999, 15, 25])
        self.assertEqual(panel.lanes[0][1](0).count('stroke-width="2"'), 2)

    def test_output_is_well_formed_and_escaped(self):
        panel = Panel("a < b", 0, 10, 5, "ms")
        panel.segments("CPU", [(0, 9, "<x>"), (9, 9.1, "too long")])
        svg = render("T & U", "d", ["n"], [panel])
        ElementTree.fromstring(svg)
        self.assertNotIn("too long", svg)


class LiveRecorder(unittest.TestCase):
    def test_led_events_and_ticks(self):
        recorder = Recorder("systick-led", 5)
        for line in ("WR 0.27 2097152\n", "[14:00:00.0000] [INFO] noise\n",
                     "TK 20000.5 20\n", "WR 500000.1 32\n"):
            recorder.feed(line)
        recorder.finish()
        update = recorder.since(0)
        self.assertEqual(update["events"], [[0.27, "led", 0], [500000.1, "led", 1]])
        self.assertEqual((update["ticks"], update["now"], update["done"]), (20, 500000.1, True))
        self.assertEqual(recorder.since(1)["events"], [[500000.1, "led", 1]])

    def test_uart_events(self):
        recorder = Recorder("uart-hello", 5)
        recorder.feed("EV main 0.25\n")
        recorder.feed("WR 0.56 72\n")
        self.assertEqual(recorder.since(0)["events"], [[0.25, "call", "main"], [0.56, "byte", 72]])

    def test_command_events_behind_the_monitor_prompt(self):
        recorder = Recorder("uart-command", 5)
        for line in ("LED 0.0 2097152\n", "WR 4.7 10\n", "uart0 WriteChar 0x6c\n",
                     "(vcm4) EV UART0_IRQHandler 100.02000\n", "RD 100.02000 108\n",
                     "EV gpio_write 101.3\n", "LED 101.3 32\n",
                     "[Domain = Elapsed Virtual Time: 00:01:02.500000000\n"):
            recorder.feed(line)
        self.assertEqual(recorder.since(0)["events"], [
            [0.0, "led", 0], [4.7, "out", 10], [100.02, "irq", 0], [100.02, "in", 108],
            [101.3, "led", 1]])
        self.assertEqual(recorder.since(0)["now"], 62.5e6)
        self.assertTrue(recorder.ready.is_set())

    def test_events_sharing_a_line_with_monitor_output(self):
        recorder = Recorder("uart-command", 5)
        recorder.feed("print 'EV UART0_IRQHandler %s' % x; print 'WR %s %s'\n")  # Hook echo.
        recorder.feed("uart0 WriteChar 0x6dEV UART0_IRQHandler 100.02\n")
        recorder.feed("RD 100.02 109machine ElapsedVirtualTime\n")
        self.assertEqual(recorder.since(0)["events"], [[100.02, "irq", 0], [100.02, "in", 109]])


class LiveInput(unittest.TestCase):
    def setUp(self):
        self.recorder = Recorder("uart-command", 5)
        self.typist = Typist(self.recorder, 1)
        self.server = ThreadingHTTPServer(("127.0.0.1", 0),
                                          make_handler(self.recorder, self.typist))
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()

    def post(self, body, **headers):
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        connection.request("POST", "/input", body,
                           {"Content-Type": "application/json", **headers})
        status = connection.getresponse().status
        connection.close()
        return status

    def test_a_line_is_queued_with_enter(self):
        self.assertEqual(self.post(json.dumps("led on")), 204)
        self.assertEqual(bytes(self.typist.bytes.queue), b"led on\r")

    def test_bad_input_is_refused(self):
        for text in ("", "a\nquit", "\u00e9", "x" * 101, 5, ["led on"], None):
            with self.subTest(text=text):
                self.assertEqual(self.post(json.dumps(text)), 400)
        self.assertEqual(self.post("not json"), 400)
        self.assertEqual(self.post(json.dumps("x" * 2000)), 400)
        self.assertTrue(self.typist.bytes.empty())

    def test_other_web_sites_are_refused(self):
        self.assertEqual(self.post('"led on"', **{"Content-Type": "text/plain"}), 403)
        self.assertEqual(self.post('"led on"', Host="example.com"), 403)
        self.assertTrue(self.typist.bytes.empty())

    def test_input_is_refused_after_the_run(self):
        self.recorder.finish()
        self.assertEqual(self.post('"led on"'), 409)


if __name__ == "__main__":
    unittest.main()
