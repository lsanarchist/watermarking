#!/usr/bin/env python3
"""
Vkladač (V) a rozpoznávač (R) statického softvérového watermarku
vloženého do zdrojového kódu výberom alternatívnych fragmentov kódu.

    p_w = V(p, w, a_v)      embed   - vloží watermark w do programu p
    w   = R(p_w, a_r)       extract - z programu p_w extrahuje watermark

Program P je bežný zdrojový kód v jazyku C bez akýchkoľvek značiek - dá sa
priamo preložiť a spustiť. Miesta pre watermark (sloty) vkladač nájde sám:
slot je miesto, kde v programe stojí jedna z alternatív daného slotu.
Program P je "upravený na vkladanie watermarku" tým, že každý slot sa
v ňom vyskytuje práve raz. Kód sa porovnáva po lexikálnych tokenoch, takže
na medzerách, odsadení a komentároch nezáleží.

Vstup vkladača:
  1. počet bitov watermarku                       (-n)
  2. súbor s alternatívami kódovania bitov        (-a, napr. alternativy.txt)
  3. zdrojový kód programu P                      (-p, napr. program_P.c)
  + samotná sekvencia bitov watermarku            (-w alebo --text)

Výstup vkladača:
  upravený zdrojový kód programu P s vloženým watermarkom (-o alebo stdout)

Príklady:
  python3 watermark.py info    -a alternativy.txt -p program_P.c
  python3 watermark.py embed   -n 16 -w 0100000101000010 \\
                               -a alternativy.txt -p program_P.c -o program_P_wm.c
  python3 watermark.py extract -n 16 -a alternativy.txt -i program_P_wm.c
"""

import argparse
import random
import re
import sys
from dataclasses import dataclass, field


class WatermarkError(Exception):
    pass


# ---------------------------------------------------------------------------
# Lexikálna analýza zdrojového kódu C
# ---------------------------------------------------------------------------

TOKEN_RE = re.compile(r"""
    (?P<skip> \s+ | //[^\n]* | /\*.*?\*/ )          # biele znaky a komentáre
  | (?P<tok>
        "(?:\\.|[^"\\\n])*"                         # reťazec
      | '(?:\\.|[^'\\\n])*'                         # znak
      | [A-Za-z_]\w*                                # identifikátor
      | \.?\d[\w.]*                                 # číslo
      | \.\.\. | <<= | >>= | -> | \+\+ | -- | << | >> | && | \|\|
      | [-+*/%&|^!=<>]=                             # zložené operátory
      | \S                                          # ostatné znaky
    )
""", re.S | re.X)


def tokenize(code):
    """Vráti zoznam tokenov (text, začiatok, koniec); komentáre vynechá."""
    return [(m.group(), m.start(), m.end())
            for m in TOKEN_RE.finditer(code) if m.lastgroup == "tok"]


def token_texts(code):
    return tuple(t[0] for t in tokenize(code))


def line_of(source, pos):
    return source.count("\n", 0, pos) + 1


# ---------------------------------------------------------------------------
# Načítanie a kontrola alternatív
# ---------------------------------------------------------------------------

@dataclass
class Slot:
    """Jedno miesto v programe, kde sa výberom alternatívy kódujú bity."""
    name: str
    bits: int
    desc: str = ""
    alts: list = field(default_factory=list)
    patterns: list = field(default_factory=list)     # tokeny každej alternatívy


def _strip_blank_lines(lines):
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    return "\n".join(line.rstrip() for line in lines)


def _contains(seq, sub):
    n = len(sub)
    return any(seq[i:i + n] == sub for i in range(len(seq) - n + 1))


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
    for s in slots:
        s.patterns = [token_texts(a) for a in s.alts]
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
        for i, pat in enumerate(s.patterns):
            if not pat:
                raise WatermarkError(f"slot {s.name}: alternatíva {i} je prázdna")
            for j, other in enumerate(s.patterns):
                if i != j and _contains(other, pat):
                    raise WatermarkError(
                        f"slot {s.name}: alternatíva {i} je totožná s alternatívou {j} "
                        f"alebo je jej časťou (nedali by sa rozlíšiť)")


# ---------------------------------------------------------------------------
# Vyhľadanie slotov v programe
# ---------------------------------------------------------------------------

@dataclass
class Found:
    """Slot nájdený v konkrétnom programe."""
    slot: Slot
    alt: int        # ktorá alternatíva tam stojí
    start: int      # poloha v zdrojovom kóde (znaky)
    end: int


def locate(source, slots):
    """Nájde v programe každý slot; vráti {meno: Found}.

    Každý slot sa musí v programe vyskytovať práve raz (v podobe ľubovoľnej
    svojej alternatívy) a sloty sa nesmú prekrývať.
    """
    toks = tokenize(source)
    texts = [t[0] for t in toks]
    found = {}
    for s in slots:
        hits = []
        for ai, pat in enumerate(s.patterns):
            n = len(pat)
            for i in range(len(texts) - n + 1):
                if texts[i] == pat[0] and tuple(texts[i:i + n]) == pat:
                    hits.append(Found(s, ai, toks[i][1], toks[i + n - 1][2]))
        if not hits:
            raise WatermarkError(
                f"slot {s.name}: v programe nie je žiadna z jeho "
                f"alternatív - program bol zmenený alebo nie je pripravený na watermark")
        if len(hits) > 1:
            lines = ", ".join(str(line_of(source, h.start)) for h in hits)
            raise WatermarkError(
                f"slot {s.name}: alternatívy sa v programe vyskytujú viackrát "
                f"(riadky {lines}) - miesto nie je jednoznačné")
        found[s.name] = hits[0]

    spans = sorted(found.values(), key=lambda f: f.start)
    for a, b in zip(spans, spans[1:]):
        if b.start < a.end:
            raise WatermarkError(f"sloty {a.slot.name} a {b.slot.name} sa v programe prekrývajú")
    return found


def render(source, found, choice):
    """Na miesto každého slotu dosadí zvolenú alternatívu (so zachovaním odsadenia)."""
    out, last = [], 0
    for f in sorted(found.values(), key=lambda f: f.start):
        frag = f.slot.alts[choice[f.slot.name]]
        line_start = source.rfind("\n", 0, f.start) + 1
        indent = re.match(r"[ \t]*", source[line_start:]).group()
        first, *rest = frag.split("\n")
        frag = "\n".join([first] + [indent + l if l else l for l in rest])
        out += [source[last:f.start], frag]
        last = f.end
    out.append(source[last:])
    return "".join(out)


# ---------------------------------------------------------------------------
# Bity watermarku
# ---------------------------------------------------------------------------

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


def embed(source, slots, bits, key=None):
    found = locate(source, slots)
    choice = choose_alternatives(slots, bits, key)
    result = render(source, found, choice)
    # kontrola: výsledok musí byť jednoznačný a watermark sa z neho musí dať prečítať
    if extract(result, slots, len(bits), key) != bits:
        raise WatermarkError("vložený watermark sa nedá spätne prečítať")
    return result, choice


# ---------------------------------------------------------------------------
# Rozpoznávač R(p_w, a_r)
# ---------------------------------------------------------------------------

def canonical(source, found):
    """Tokeny programu, v ktorom sú všetky sloty nastavené na alternatívu 0."""
    return token_texts(render(source, found, {name: 0 for name in found}))


def extract(source, slots, nbits=None, key=None, original=None):
    """Extrahuje watermark.

    Ak je zadaný aj pôvodný program P (`original`), overí navyše, že sa
    program s watermarkom od neho nelíši nikde mimo slotov.
    """
    found = locate(source, slots)
    if original is not None:
        if canonical(source, found) != canonical(original, locate(original, slots)):
            raise WatermarkError(
                "program sa od programu P líši aj mimo miest watermarku - "
                "nejde o (nezmenenú) kópiu programu P")
    order, perms = keyed_layout(slots, key)
    bits = "".join(f"{perms[s.name].index(found[s.name].alt):0{s.bits}b}" for s in order)
    return bits if nbits is None else bits[:nbits]


# ---------------------------------------------------------------------------
# Príkazový riadok
# ---------------------------------------------------------------------------

def read_file(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def print_layout(slots, choice=None, key=None, source=None, found=None, out=sys.stderr):
    order, perms = keyed_layout(slots, key)
    pos = 0
    print(f"{'slot':<5} {'bity':>4}  {'pozície':<8} {'alt':>3}  {'riadok':>6}  popis", file=out)
    for s in order:
        span = f"{pos}-{pos + s.bits - 1}" if s.bits > 1 else f"{pos}"
        alt = "" if choice is None else choice[s.name]
        line = "" if found is None else line_of(source, found[s.name].start)
        print(f"{s.name:<5} {s.bits:>4}  {span:<8} {alt:>3}  {line:>6}  {s.desc}", file=out)
        pos += s.bits
    print(f"kapacita: {pos} bitov", file=out)


def cmd_info(args):
    slots = load_alternatives(args.alternatives)
    source = found = choice = None
    if args.program:
        source = read_file(args.program)
        found = locate(source, slots)
        choice = {name: f.alt for name, f in found.items()}
        print(f"program {args.program}: OK (všetkých {len(slots)} slotov nájdených, "
              f"každý práve raz)")
    print_layout(slots, choice, args.key, source, found, out=sys.stdout)
    for s in slots:
        print(f"\n[{s.name}] {s.desc}")
        for i, a in enumerate(s.alts):
            first, *rest = a.split("\n")
            print(f"  {i:0{s.bits}b}: {first}")
            for line in rest:
                print(f"  {'':{s.bits}}  {line}")


def cmd_embed(args):
    slots = load_alternatives(args.alternatives)
    source = read_file(args.program)

    if args.text is not None:
        bits = text_to_bits(args.text)
    else:
        bits = parse_bits(args.watermark)
    if args.nbits < 1:
        raise WatermarkError("počet bitov musí byť kladné číslo")
    if len(bits) != args.nbits:
        raise WatermarkError(
            f"zadaný počet bitov je {args.nbits}, watermark má {len(bits)} bitov")

    result, choice = embed(source, slots, bits, args.key)

    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(result)
    else:
        sys.stdout.write(result)

    if not args.quiet:
        print(f"watermark ({len(bits)} b): {bits}", file=sys.stderr)
        print_layout(slots, choice, args.key, result, locate(result, slots))
        if args.output:
            print(f"výstup zapísaný do {args.output}", file=sys.stderr)


def cmd_extract(args):
    slots = load_alternatives(args.alternatives)
    source = read_file(args.input)
    original = read_file(args.program) if args.program else None
    bits = extract(source, slots, args.nbits, args.key, original)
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
                   help="zdrojový kód programu P (bežný kód v C)")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("-w", "--watermark", help="watermark ako sekvencia bitov, napr. 1011001")
    g.add_argument("-t", "--text", help="watermark ako text (8 bitov UTF-8 na bajt)")
    p.add_argument("-o", "--output", help="výstupný súbor (predvolene stdout)")
    p.add_argument("-q", "--quiet", action="store_true", help="nevypisovať rozloženie bitov")
    p.set_defaults(func=cmd_embed)

    p = sub.add_parser("extract", help="extrahovať watermark z programu P_w")
    common(p)
    p.add_argument("-i", "--input", required=True, help="program s watermarkom")
    p.add_argument("-p", "--program",
                   help="voliteľne pôvodný program P - overí, že kód nebol zmenený mimo slotov")
    p.add_argument("-n", "--nbits", type=int, help="počet bitov (predvolene celá kapacita)")
    p.add_argument("-t", "--text", action="store_true", help="dekódovať bity aj ako text")
    p.set_defaults(func=cmd_extract)

    p = sub.add_parser("info", help="vypísať sloty, alternatívy a kapacitu")
    common(p)
    p.add_argument("-p", "--program", help="voliteľne nájsť sloty v programe P")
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
