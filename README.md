# Zadanie 2 – softvérový watermarking zdrojového kódu

Statický watermark uložený v kóde programu: každý bit (resp. skupina bitov)
watermarku sa zakóduje **výberom jednej z viacerých sémanticky ekvivalentných
alternatív fragmentu kódu** (alternatívne príkazy, poradie príkazov v bloku,
alternatívne knižničné funkcie). Program s watermarkom sa správa úplne rovnako
ako pôvodný program.

Úplná dokumentácia: [DOKUMENTACIA.md](DOKUMENTACIA.md) / [DOKUMENTACIA.pdf](DOKUMENTACIA.pdf).

| Súbor | Obsah |
|---|---|
| [alternativy.txt](alternativy.txt) | **úloha 1** – 10 slotov s alternatívami kódovania bitov (spolu 18 bitov) |
| [program_P.c](program_P.c) | **úloha 2** – program P, bežný kód v C bez značiek; každý slot je v ňom práve raz |
| [watermark.py](watermark.py) | **úloha 3** – vkladač watermarku (`embed`); navyše rozpoznávač (`extract`) a výpis (`info`) |
| [priklad/program_P_wm.c](priklad/program_P_wm.c) | ukážkový výstup – program P s vloženým watermarkom `AB` (16 bitov) |
| [demo.sh](demo.sh) | ukážka celého postupu krok za krokom |
| [test_watermark.py](test_watermark.py) | automatické testy (preklad, správanie, extrakcia) |
| [make_pdf.py](make_pdf.py) | vygeneruje DOKUMENTACIA.pdf z DOKUMENTACIA.md |

Program P neobsahuje žiadne zástupné symboly – vkladač miesta pre watermark
nájde sám podľa toho, že na nich stojí jedna z alternatív slotu (porovnáva
lexikálne tokeny, takže na formátovaní a komentároch nezáleží).

## Použitie

```
# vloženie watermarku (vstup: počet bitov, alternatívy, program P)
python3 watermark.py embed -n 16 -w 0100000101000010 \
        -a alternativy.txt -p program_P.c -o program_P_wm.c

# rozpoznanie watermarku (-p voliteľne overí, že kód nebol zmenený mimo slotov)
python3 watermark.py extract -n 16 -t -a alternativy.txt -i program_P_wm.c -p program_P.c

# prehľad slotov, ich riadkov v programe P a všetkých alternatív
python3 watermark.py info -a alternativy.txt -p program_P.c

# ukážka a testy
./demo.sh
python3 test_watermark.py
```

Watermark možno zadať aj ako text (`-t AB`, 8 bitov na bajt UTF-8) a pridať
tajný kľúč (`-k heslo`), ktorý pomieša rozloženie bitov.

Požiadavky: Python 3.8+ (bez ďalších knižníc), `gcc`. Na generovanie PDF
navyše balíky `markdown` a `weasyprint`.
