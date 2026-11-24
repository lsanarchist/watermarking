#!/usr/bin/env python3
"""
Vkladač (V) a rozpoznávač (R) statického softvérového watermarku
vloženého do zdrojového kódu výberom alternatívnych fragmentov kódu.

    p_w = V(p, w, a_v)      embed   - vloží watermark w do programu p
    w   = R(p_w, a_r)       extract - z programu p_w extrahuje watermark

Vstup vkladača:
  1. počet bitov watermarku                       (-n)
  2. súbor s alternatívami kódovania bitov        (-a, napr. alternativy.txt)
  3. zdrojový kód programu P so zástupnými
     symbolmi {{Wxx}} pre miesta watermarku       (-p, napr. program_P.tpl.c)
  + samotná sekvencia bitov watermarku            (-w alebo --text)

Výstup vkladača:
  upravený zdrojový kód programu P s vloženým watermarkom (-o alebo stdout)

Príklady:
  python3 watermark.py info    -a alternativy.txt -p program_P.tpl.c
  python3 watermark.py embed   -n 16 -w 0100000101000010 \\
                               -a alternativy.txt -p program_P.tpl.c -o program_P.c
  python3 watermark.py extract -n 16 -a alternativy.txt -p program_P.tpl.c -i program_P.c
"""

import argparse
import random
import re
import sys
from dataclasses import dataclass, field

PLACEHOLDER_RE = re.compile(r"\{\{(\w+)\}\}")


class WatermarkError(Exception):
    pass


@dataclass
class Slot:
    """Jedno miesto v programe, kde sa výberom alternatívy kódujú bity."""
    name: str
    bits: int
    desc: str = ""
    alts: list = field(default_factory=list)


# ---------------------------------------------------------------------------
# Načítanie a kontrola vstupov
# ---------------------------------------------------------------------------

def _strip_blank_lines(lines):
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    return "\n".join(line.rstrip() for line in lines)


def _normalize(code):
    """Kód bez bielych znakov - na porovnávanie fragmentov."""
    return "".join(code.split())


def load_alternatives(path):
    """Načíta súbor s alternatívami (formát je popísaný v alternativy.txt)."""
    slots = []
    cur = None          # aktuálne čítaný slot
    body = None         # riadky aktuálne čítanej alternatívy

    def close_alt():
        nonlocal body
        if body is not None:
            cur.alts.append(_strip_blank_lines(body))
            body = None

    with open(path, encoding="utf-8") as f:
        for lineno, raw in enumerate(f, 1):
            line = raw.rstrip("\n")
            stripped = line.strip()
            where = f"{path}:{lineno}"

            if stripped.startswith("@slot"):
                if cur is not None:
                    raise WatermarkError(f"{where}: chýba @end pre slot {cur.name}")
                parts = stripped.split()
                if len(parts) != 3 or not parts[2].isdigit():
                    raise WatermarkError(f"{where}: očakávané '@slot MENO POCET_BITOV'")
                cur = Slot(parts[1], int(parts[2]))
            elif stripped.startswith("@desc"):
                if cur is None:
                    raise WatermarkError(f"{where}: @desc mimo slotu")
                cur.desc = stripped[len("@desc"):].strip()
            elif stripped == "@alt":
                if cur is None:
                    raise WatermarkError(f"{where}: @alt mimo slotu")
                close_alt()
                body = []
            elif stripped == "@end":
                if cur is None:
                    raise WatermarkError(f"{where}: @end mimo slotu")
                close_alt()
                slots.append(cur)
                cur = None
            elif body is not None:
                body.append(line)
            elif stripped and not stripped.startswith("#"):
                raise WatermarkError(f"{where}: neočakávaný riadok: {stripped!r}")

    if cur is not None:
        raise WatermarkError(f"{path}: chýba @end pre slot {cur.name}")
    validate_slots(slots)
    return slots


def validate_slots(slots):
    if not slots:
        raise WatermarkError("súbor s alternatívami neobsahuje žiadny slot")
    names = set()
    for s in slots:
        if s.name in names:
            raise WatermarkError(f"slot {s.name} je definovaný viackrát")
        names.add(s.name)
        if s.bits < 1:
            raise WatermarkError(f"slot {s.name}: počet bitov musí byť aspoň 1")
        if len(s.alts) != 2 ** s.bits:
            raise WatermarkError(
                f"slot {s.name}: pre {s.bits} bit(y) treba {2 ** s.bits} "
                f"alternatív, zadaných je {len(s.alts)}")
        seen = {}
        for i, alt in enumerate(s.alts):
            if not alt:
                raise WatermarkError(f"slot {s.name}: alternatíva {i} je prázdna")
            key = _normalize(alt)
            if key in seen:
                raise WatermarkError(
                    f"slot {s.name}: alternatívy {seen[key]} a {i} sú totožné "
                    f"(nedali by sa rozlíšiť pri extrakcii)")
            seen[key] = i


def load_template(path, slots):
    with open(path, encoding="utf-8") as f:
        template = f.read()
    check_template(template, slots)
    return template


def check_template(template, slots):
    by_name = {s.name: s for s in slots}
    used = {}
    for m in PLACEHOLDER_RE.finditer(template):
        name = m.group(1)
        if name not in by_name:
            raise WatermarkError(f"šablóna obsahuje {{{{{name}}}}}, slot {name} nie je definovaný")
        used[name] = used.get(name, 0) + 1
        # viacriadkový fragment smie stáť len samostatne na riadku
        line_start = template.rfind("\n", 0, m.start()) + 1
        line_end = template.find("\n", m.end())
        line_end = len(template) if line_end == -1 else line_end
        inline = template[line_start:m.start()].strip() or template[m.end():line_end].strip()
        if inline and any("\n" in a for a in by_name[name].alts):
            raise WatermarkError(
                f"slot {name}: viacriadkové alternatívy, ale {{{{{name}}}}} "
                f"nie je v šablóne samostatne na riadku")
    for s in slots:
        if used.get(s.name, 0) != 1:
            raise WatermarkError(
                f"slot {s.name} sa musí v šablóne vyskytovať práve raz "
                f"(výskytov: {used.get(s.name, 0)})")


def parse_bits(text):
    bits = re.sub(r"[\s_]", "", text)
    if not re.fullmatch(r"[01]*", bits):
        raise WatermarkError("watermark smie obsahovať iba znaky 0 a 1")
    return bits


def text_to_bits(text):
    return "".join(f"{b:08b}" for b in text.encode("utf-8"))


def bits_to_text(bits):
    data = bytes(int(bits[i:i + 8], 2) for i in range(0, len(bits) - len(bits) % 8, 8))
    return data.decode("utf-8", errors="replace")


# ---------------------------------------------------------------------------
# Kľúč: voliteľná permutácia poradia slotov a priradenia hodnôt alternatívam
# ---------------------------------------------------------------------------

def keyed_layout(slots, key):
    """Vráti (poradie slotov, {meno: permutácia}) odvodené z tajného kľúča.

    Bez kľúča je poradie podľa súboru a hodnota v kóduje alternatívu v.
    S kľúčom sa poradie slotov aj priradenie hodnôt alternatívam pomieša
    pseudonáhodne, takže bez kľúča sa watermark nedá správne prečítať.
    """
    order = list(slots)
    perms = {s.name: list(range(len(s.alts))) for s in slots}
    if key is not None:
        rng = random.Random("wm-key:" + key)
        rng.shuffle(order)
        for s in slots:
            rng.shuffle(perms[s.name])
    return order, perms


def capacity(slots):
    return sum(s.bits for s in slots)


# ---------------------------------------------------------------------------
# Vkladač V(p, w, a_v)
# ---------------------------------------------------------------------------

def choose_alternatives(slots, bits, key=None):
    """Rozdelí bity watermarku do slotov; vráti {meno: index alternatívy}."""
    cap = capacity(slots)
    if len(bits) > cap:
        raise WatermarkError(
            f"watermark má {len(bits)} bitov, program P unesie najviac {cap}")
    order, perms = keyed_layout(slots, key)
    choice, pos = {}, 0
    for s in order:
        chunk = bits[pos:pos + s.bits].ljust(s.bits, "0")   # nevyužité bity = 0
        pos += s.bits
        choice[s.name] = perms[s.name][int(chunk, 2)]
    return choice


def render(template, slots, choice):
    """Nahradí zástupné symboly zvolenými alternatívami (so zachovaním odsadenia)."""
    by_name = {s.name: s for s in slots}

    def repl(m):
        frag = by_name[m.group(1)].alts[choice[m.group(1)]]
        line_start = template.rfind("\n", 0, m.start()) + 1
        indent = template[line_start:m.start()]
        lines = frag.split("\n")
        return "\n".join([lines[0]] + [indent + l if l else l for l in lines[1:]])

    return PLACEHOLDER_RE.sub(repl, template)


def embed(template, slots, bits, key=None):
    choice = choose_alternatives(slots, bits, key)
    return render(template, slots, choice), choice


# ---------------------------------------------------------------------------
# Rozpoznávač R(p_w, a_r)  (informované rozpoznávanie: šablóna + alternatívy)
# ---------------------------------------------------------------------------

def _ws_pattern(code):
    """Regex pre fragment kódu, tolerantný voči zmenám bielych znakov."""
    return r"\s*".join(re.escape(tok) for tok in code.split())


def build_recognizer(template, slots):
    by_name = {s.name: s for s in slots}
    parts, last = [], 0
    for m in PLACEHOLDER_RE.finditer(template):
        parts.append(_ws_pattern(template[last:m.start()]))
        s = by_name[m.group(1)]
        alts = "|".join(f"(?:{_ws_pattern(a)})" for a in s.alts)
        parts.append(f"(?P<{s.name}>{alts})")
        last = m.end()
    parts.append(_ws_pattern(template[last:]))
    return re.compile(r"\s*" + r"\s*".join(parts) + r"\s*")


def extract(source, template, slots, nbits=None, key=None):
    m = build_recognizer(template, slots).fullmatch(source)
    if m is None:
        raise WatermarkError(
            "program nezodpovedá šablóne - kód bol zmenený aj mimo miest "
            "watermarku, watermark sa nedá rozpoznať")
    order, perms = keyed_layout(slots, key)
    bits = []
    for s in order:
        found = _normalize(m.group(s.name))
        idx = next(i for i, a in enumerate(s.alts) if _normalize(a) == found)
        bits.append(f"{perms[s.name].index(idx):0{s.bits}b}")
    bits = "".join(bits)
    return bits if nbits is None else bits[:nbits]


# ---------------------------------------------------------------------------
# Príkazový riadok
# ---------------------------------------------------------------------------

def print_layout(slots, choice=None, key=None, out=sys.stderr):
    order, perms = keyed_layout(slots, key)
    pos = 0
    print(f"{'slot':<5} {'bity':>4}  {'pozície':<8} {'alt':>3}  popis", file=out)
    for s in order:
        span = f"{pos}-{pos + s.bits - 1}" if s.bits > 1 else f"{pos}"
        alt = "" if choice is None else choice[s.name]
        print(f"{s.name:<5} {s.bits:>4}  {span:<8} {alt:>3}  {s.desc}", file=out)
        pos += s.bits
    print(f"kapacita: {pos} bitov", file=out)


def cmd_info(args):
    slots = load_alternatives(args.alternatives)
    if args.program:
        load_template(args.program, slots)
        print(f"šablóna {args.program}: OK (všetkých {len(slots)} slotov nájdených)")
    print_layout(slots, key=args.key, out=sys.stdout)
    for s in slots:
        print(f"\n[{s.name}] {s.desc}")
        for i, a in enumerate(s.alts):
            first, *rest = a.split("\n")
            print(f"  {i:0{s.bits}b}: {first}")
            for line in rest:
                print(f"  {'':{s.bits}}  {line}")


def cmd_embed(args):
    slots = load_alternatives(args.alternatives)
    template = load_template(args.program, slots)

    if args.text is not None:
        bits = text_to_bits(args.text)
    else:
        bits = parse_bits(args.watermark)
    if args.nbits < 1:
        raise WatermarkError("počet bitov musí byť kladné číslo")
    if len(bits) != args.nbits:
        raise WatermarkError(
            f"zadaný počet bitov je {args.nbits}, watermark má {len(bits)} bitov")

    result, choice = embed(template, slots, bits, args.key)

    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(result)
    else:
        sys.stdout.write(result)

    if not args.quiet:
        print(f"watermark ({len(bits)} b): {bits}", file=sys.stderr)
        print_layout(slots, choice, args.key)
        if args.output:
            print(f"výstup zapísaný do {args.output}", file=sys.stderr)


def cmd_extract(args):
    slots = load_alternatives(args.alternatives)
    template = load_template(args.program, slots)
    with open(args.input, encoding="utf-8") as f:
        source = f.read()
    bits = extract(source, template, slots, args.nbits, args.key)
    print(bits)
    if args.text:
        print(bits_to_text(bits))


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Vkladanie a rozpoznávanie watermarku v zdrojovom kóde programu P.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p):
        p.add_argument("-a", "--alternatives", required=True,
                       help="súbor s alternatívami kódovania bitov")
        p.add_argument("-k", "--key", help="voliteľný tajný kľúč (permutuje rozloženie)")

    p = sub.add_parser("embed", help="vložiť watermark do programu P")
    common(p)
    p.add_argument("-n", "--nbits", type=int, required=True,
                   help="počet bitov vkladaného watermarku")
    p.add_argument("-p", "--program", required=True,
                   help="zdrojový kód programu P so zástupnými symbolmi {{Wxx}}")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("-w", "--watermark", help="watermark ako sekvencia bitov, napr. 1011001")
    g.add_argument("-t", "--text", help="watermark ako text (8 bitov UTF-8 na bajt)")
    p.add_argument("-o", "--output", help="výstupný súbor (predvolene stdout)")
    p.add_argument("-q", "--quiet", action="store_true", help="nevypisovať rozloženie bitov")
    p.set_defaults(func=cmd_embed)

    p = sub.add_parser("extract", help="extrahovať watermark z programu P_w")
    common(p)
    p.add_argument("-p", "--program", required=True, help="šablóna programu P")
    p.add_argument("-i", "--input", required=True, help="program s watermarkom")
    p.add_argument("-n", "--nbits", type=int, help="počet bitov (predvolene celá kapacita)")
    p.add_argument("-t", "--text", action="store_true", help="dekódovať bity aj ako text")
    p.set_defaults(func=cmd_extract)

    p = sub.add_parser("info", help="vypísať sloty, alternatívy a kapacitu")
    common(p)
    p.add_argument("-p", "--program", help="voliteľne skontrolovať aj šablónu")
    p.set_defaults(func=cmd_info)

    args = ap.parse_args(argv)
    try:
        args.func(args)
    except (WatermarkError, OSError) as e:
        print(f"chyba: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
