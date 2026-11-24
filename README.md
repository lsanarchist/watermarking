# Zadanie 2 – softvérový watermarking zdrojového kódu

Statický watermark uložený v kóde programu: každý bit (resp. skupina bitov)
watermarku sa zakóduje **výberom jednej z viacerých sémanticky ekvivalentných
alternatív fragmentu kódu** (alternatívne príkazy, poradie príkazov v bloku,
alternatívne knižničné funkcie). Program s watermarkom sa správa úplne rovnako
ako pôvodný program.

| Súbor | Obsah |
|---|---|
| [alternativy.txt](alternativy.txt) | **úloha 1** – 10 slotov s alternatívami kódovania bitov |
| [program_P.tpl.c](program_P.tpl.c) | **úloha 2** – zdrojový kód programu P upravený na vkladanie watermarku (zástupné symboly `{{W01}}`…`{{W10}}`) |
| [watermark.py](watermark.py) | **úloha 3** – vkladač watermarku (`embed`); navyše rozpoznávač (`extract`) a výpis (`info`) |
| [priklad/program_P_wm.c](priklad/program_P_wm.c) | ukážkový výstup – program P s vloženým watermarkom `AB` (16 bitov) |
| [test_watermark.py](test_watermark.py) | automatické testy (preklad, správanie, extrakcia) |

## 1. Alternatívy kódovania (10 slotov, kapacita 18 bitov)

Slot s *k* bitmi má 2^*k* alternatív; alternatíva s indexom *i* kóduje
hodnotu *i* na *k* bitoch (MSB first).

| Slot | Bity | Technika | Alternatívy |
|---|---|---|---|
| W01 | 2 | alternatívny príkaz – inkrementácia | `i++` · `++i` · `i += 1` · `i = i + 1` |
| W02 | 3 | **poradie** 4 nezávislých príkazov v bloku | 8 z 24 permutácií inicializácií `sum`, `evens`, `min`, `max` |
| W03 | 2 | priradenie / indexovanie vs. ukazovateľ | `sum += a[i];` · `sum = sum + a[i];` · `sum = a[i] + sum;` · `sum += *(a + i);` |
| W04 | 2 | ekvivalentné relačné výrazy | `a[i] > max` · `max < a[i]` · `!(a[i] <= max)` · `!(max >= a[i])` |
| W05 | 1 | riadiaca štruktúra | `if (a[i] < min) min = a[i];` · `min = (a[i] < min) ? a[i] : min;` |
| W06 | 2 | aritmetika vs. bitové operácie | `a[i] % 2 == 0` · `(a[i] & 1) == 0` · `!(a[i] % 2)` · `!(a[i] & 1)` |
| W07 | 2 | alternatívny algoritmus výmeny | pomocná premenná (2 poradia) · XOR swap (2 poradia) |
| W08 | 2 | pretypovanie | `(double)sum / n` · `sum / (double)n` · `1.0 * sum / n` · `(double)sum / (double)n` |
| W09 | 1 | **alternatívna knižničná funkcia** | `printf("…\n");` · `puts("…");` |
| W10 | 1 | literál vs. makro knižnice | `return 0;` · `return EXIT_SUCCESS;` |

Spolu 2+3+2+2+1+2+2+2+1+1 = **18 bitov**. Všetky alternatívy sú pri danom
programe ekvivalentné (overené testami – rovnaký výstup pre rôzne vstupy,
preklad bez varovaní s `-Wall -Wextra -pedantic -Werror`).

### Formát súboru s alternatívami

```
@slot W05 1
@desc Aktualizácia minima (príkaz if vs. ternárny operátor)
@alt
if (a[i] < min)
    min = a[i];
@alt
min = (a[i] < min) ? a[i] : min;
@end
```

Viacriadkové fragmenty sa zapisujú bez odsadenia, vkladač ich odsadí podľa
miesta v šablóne. Riadky začínajúce `#` mimo alternatív sú komentáre.

## 2. Program P

Program načíta celé čísla (z argumentov, inak predvolené dáta), vypíše počet,
súčet, minimum, maximum, počet párnych čísel, priemer a zoradenú postupnosť
(bubble sort). V šablóne [program_P.tpl.c](program_P.tpl.c) sú miesta pre
watermark označené `{{Wxx}}`; každý slot sa v nej vyskytuje práve raz.

## 3. Vkladač watermarku

```
python3 watermark.py embed -n <počet_bitov> -w <bity> \
        -a alternativy.txt -p program_P.tpl.c -o program_P.c
```

**Vstup:**
1. `-n` – počet bitov watermarku (1 … 18; musí sa zhodovať s dĺžkou `-w`),
2. `-a` – súbor s alternatívami kódovania bitov,
3. `-p` – zdrojový kód programu P upravený na vkladanie watermarku,
4. `-w` – samotný watermark ako sekvencia bitov (alebo `-t TEXT` – text sa
   prevedie na bity, 8 bitov na bajt UTF-8).

**Výstup:** upravený kód programu P s vloženým watermarkom (`-o` súbor,
inak štandardný výstup). Na stderr sa vypíše, ktoré bity padli do ktorého
slotu a ktorá alternatíva bola zvolená (`-q` to potlačí).

Postup: bity sa berú postupne v poradí slotov zo súboru alternatív; slot
s *k* bitmi zoberie ďalších *k* bitov a vyberie alternatívu s týmto indexom.
Ak je watermark kratší ako kapacita, zvyšné bity sa doplnia nulami.

Voliteľný tajný kľúč `-k` pseudonáhodne permutuje poradie slotov aj priradenie
hodnôt alternatívam, takže bez kľúča sa watermark nedá správne prečítať.

### Príklad

```
$ python3 watermark.py embed -n 16 -t AB -a alternativy.txt -p program_P.tpl.c -o priklad/program_P_wm.c
watermark (16 b): 0100000101000010
slot  bity  pozície  alt  popis
W01      2  0-1        1  Inkrementácia riadiacej premennej cyklu ...
W02      3  2-4        0  Poradie nezávislých inicializačných príkazov ...
...

$ gcc -std=c99 -Wall -Wextra -o program_P priklad/program_P_wm.c && ./program_P
Program P - statistika postupnosti
vstup    : 42 -7 15 8 23 4 -16 108 0 31
...
```

### Rozpoznávač (navyše)

Informované rozpoznávanie – s pomocnou informáciou *a_r* = šablóna programu P
a súbor alternatív. Je tolerantné voči zmene formátovania (bielych znakov);
ak bol kód zmenený aj mimo miest watermarku, ohlási chybu.

```
$ python3 watermark.py extract -n 16 -t -a alternativy.txt -p program_P.tpl.c -i priklad/program_P_wm.c
0100000101000010
AB
```

Prehľad slotov a všetkých alternatív: `python3 watermark.py info -a alternativy.txt -p program_P.tpl.c`

## Testy

```
python3 test_watermark.py
```

Overí, že každá alternatíva každého slotu sa preloží bez varovaní, program
s ľubovoľným watermarkom (aj s kľúčom) dáva rovnaký výstup ako bez neho,
vložený watermark sa dá spätne extrahovať a nesprávny počet bitov či príliš
dlhý watermark vkladač odmietne. Vyžaduje Python 3.8+ a `gcc`.
