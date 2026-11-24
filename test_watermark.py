#!/usr/bin/env python3
"""
Testy vkladača/rozpoznávača watermarku.

Overuje, že:
  * každá alternatíva každého slotu sa preloží bez varovaní (gcc -Wall -Wextra -Werror),
  * program s ľubovoľným watermarkom sa správa rovnako ako bez neho,
  * vložený watermark sa dá z kódu spätne extrahovať (aj s kľúčom),
  * extrakcia je odolná voči zmene formátovania (bielych znakov).

Spustenie:  python3 test_watermark.py
"""

import os
import random
import re
import shutil
import subprocess
import tempfile
import unittest

import watermark as wm

HERE = os.path.dirname(os.path.abspath(__file__))
ALT = os.path.join(HERE, "alternativy.txt")
TPL = os.path.join(HERE, "program_P.tpl.c")
CC = shutil.which("gcc") or shutil.which("cc")
CFLAGS = ["-std=c99", "-Wall", "-Wextra", "-pedantic", "-Werror"]
INPUTS = [[], ["5"], ["3", "-1", "4", "-1", "5", "-9", "2", "6"], ["-8", "-3", "0"]]


class WatermarkTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.slots = wm.load_alternatives(ALT)
        cls.template = wm.load_template(TPL, cls.slots)
        cls.cap = wm.capacity(cls.slots)
        cls.tmp = tempfile.mkdtemp(prefix="wm-test-")
        cls.reference = None
        if CC:
            cls.reference = cls.run_program(wm.embed(cls.template, cls.slots, "")[0], "ref")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    @classmethod
    def run_program(cls, source, tag):
        src = os.path.join(cls.tmp, f"{tag}.c")
        exe = os.path.join(cls.tmp, tag)
        with open(src, "w", encoding="utf-8") as f:
            f.write(source)
        subprocess.run([CC, *CFLAGS, "-o", exe, src], check=True, capture_output=True, text=True)
        outs = []
        for args in INPUTS:
            r = subprocess.run([exe, *args], capture_output=True, text=True, check=True)
            outs.append(r.stdout)
        return outs

    def bits_for_value(self, v):
        """Watermark, ktorý v každom slote vyberie alternatívu v mod 2^k."""
        return "".join(f"{v % 2 ** s.bits:0{s.bits}b}" for s in self.slots)

    def test_capacity_and_slots(self):
        self.assertEqual(len(self.slots), 10)
        self.assertEqual(self.cap, 18)

    def test_every_alternative_roundtrip(self):
        for v in range(max(len(s.alts) for s in self.slots)):
            bits = self.bits_for_value(v)
            code, choice = wm.embed(self.template, self.slots, bits)
            self.assertNotIn("{{", code)
            for s in self.slots:
                self.assertEqual(choice[s.name], v % len(s.alts))
            self.assertEqual(wm.extract(code, self.template, self.slots), bits)

    @unittest.skipUnless(CC, "chýba prekladač C")
    def test_every_alternative_compiles_and_behaves_same(self):
        for v in range(max(len(s.alts) for s in self.slots)):
            code, _ = wm.embed(self.template, self.slots, self.bits_for_value(v))
            self.assertEqual(self.run_program(code, f"all{v}"), self.reference, f"v={v}")

    @unittest.skipUnless(CC, "chýba prekladač C")
    def test_random_watermarks(self):
        rng = random.Random(2026)
        for k in range(15):
            n = rng.randint(1, self.cap)
            bits = "".join(rng.choice("01") for _ in range(n))
            key = None if k % 2 else f"tajny-kluc-{k}"
            code, _ = wm.embed(self.template, self.slots, bits, key)
            self.assertEqual(wm.extract(code, self.template, self.slots, n, key), bits)
            self.assertEqual(self.run_program(code, f"rnd{k}"), self.reference)

    def test_different_watermarks_give_different_code(self):
        a, _ = wm.embed(self.template, self.slots, "0" * self.cap)
        b, _ = wm.embed(self.template, self.slots, "1" * self.cap)
        self.assertNotEqual(a, b)

    def test_key_changes_layout(self):
        bits = "101100111000101101"
        plain, _ = wm.embed(self.template, self.slots, bits)
        keyed, _ = wm.embed(self.template, self.slots, bits, "heslo")
        self.assertNotEqual(plain, keyed)
        self.assertEqual(wm.extract(keyed, self.template, self.slots, key="heslo"), bits)
        self.assertNotEqual(wm.extract(keyed, self.template, self.slots, key="ine"), bits)

    def test_extract_survives_reformatting(self):
        bits = "110110011010011101"
        code, _ = wm.embed(self.template, self.slots, bits)
        reformatted = re.sub(r"[ \t]+", "  ", code).replace("\n", "\n\n")
        self.assertEqual(wm.extract(reformatted, self.template, self.slots), bits)

    def test_extract_detects_foreign_change(self):
        code, _ = wm.embed(self.template, self.slots, "1" * self.cap)
        with self.assertRaises(wm.WatermarkError):
            wm.extract(code.replace("MAX_COUNT 64", "MAX_COUNT 65"), self.template, self.slots)

    def test_too_many_bits(self):
        with self.assertRaises(wm.WatermarkError):
            wm.embed(self.template, self.slots, "1" * (self.cap + 1))

    def test_cli_rejects_wrong_bit_count(self):
        rc = wm.main(["embed", "-n", "5", "-w", "1010", "-a", ALT, "-p", TPL, "-q",
                      "-o", os.path.join(self.tmp, "x.c")])
        self.assertEqual(rc, 1)

    def test_text_conversion(self):
        self.assertEqual(wm.text_to_bits("AB"), "0100000101000010")
        self.assertEqual(wm.bits_to_text("0100000101000010"), "AB")


if __name__ == "__main__":
    unittest.main(verbosity=2)
