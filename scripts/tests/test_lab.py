import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import lab


class BoardConsistency(unittest.TestCase):
    def setUp(self):
        self.config = lab.load_config()
        self.repl = (lab.BOARD / "platform.repl").read_text()
        self.linker = (lab.PROJECT / "linker" / "cortexm4.ld").read_text()
        self.header = (lab.PROJECT / "include" / "board.h").read_text()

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
            ("linker_text", "128K", "64K"),
            ("linker_text", "512K", "1M"),
            ("header_text", "80000000u", "72000000u"),
            ("header_text", "0x40001000u", "0x40003000u"),
        ]:
            with self.subTest(case=case):
                self.assert_detected(*case)

    def test_reserved_peripheral_must_not_be_simulated(self):
        repl = self.repl + "\ngpioa: GPIOPort.STM32_GPIOPort @ sysbus 0x40000000\n"
        self.assertTrue(any("reserved" in p for p in self.problems(repl_text=repl)))

    def test_overlap_is_detected(self):
        config = copy.deepcopy(self.config)
        config["peripherals"]["timer0"]["base"] = 0x40001800
        self.assertTrue(any("overlaps" in p for p in self.problems(config=config)))


if __name__ == "__main__":
    unittest.main()
