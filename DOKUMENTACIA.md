# Zadanie 2 – Softvérový watermarking zdrojového kódu

**Dokumentácia riešenia**

Autor: *(doplniť meno)*  
Predmet: *(doplniť)*

---

## 1. Zadanie

1. Nájsť 10 alternatív fragmentov programového kódu, z ktorých každá umožní
   kódovať dodatočnú informáciu nesúcu určitý počet bitov watermarku.
2. Zostaviť zdrojový kód programu P, ktorý bude pomocou týchto alternatív
   niesť watermark.
3. Vytvoriť program, ktorý vloží watermark tvorený sekvenciou bitov do
   zdrojového kódu programu P.
    - **Vstup:** počet bitov watermarku, alternatívy kódovania jednotlivých
      bitov, zdrojový kód programu P upravený na vkladanie watermarku.
    - **Výstup:** upravený kód programu P s vloženým watermarkom.

## 2. Prehľad riešenia

Riešenie realizuje **statický watermark uložený v kóde** programu. Informácia
sa nekóduje pridaním nového kódu, ale **výberom jednej z viacerých sémanticky
ekvivalentných alternatív** toho istého fragmentu – alternatívne príkazy,
poradie príkazov v bloku a alternatívne knižničné funkcie (techniky
z prednášky). Program s watermarkom sa preto správa úplne rovnako ako bez neho.

| Časť zadania | Súbor | Obsah |
|---|---|---|
| úloha 1 | `alternativy.txt` | 10 miest (slotov) s alternatívami, spolu 18 bitov |
| úloha 2 | `program_P.c` | program P – bežný program v jazyku C, v ktorom je každý slot práve raz |
| úloha 3 | `watermark.py` | vkladač watermarku (príkaz `embed`) |
| ukážka výstupu | `priklad/program_P_wm.c` | program P s vloženým watermarkom `AB` (16 bitov) |
| ukážka | `demo.sh` | predvedenie celého postupu krok za krokom |
| testy | `test_watermark.py` | 15 automatických testov |

Navyše oproti zadaniu obsahuje `watermark.py` aj **rozpoznávač** (`extract`),
voliteľný **tajný kľúč** (`-k`) a výpis alternatív (`info`).

Požiadavky: Python 3.8 alebo novší (bez ďalších knižníc), `gcc` na preklad
programu P a spustenie testov.

## 3. Princíp kódovania

Miesto v programe, ktoré možno zapísať viacerými rovnocennými spôsobmi,
nazývame **slot**. Slot nesúci *k* bitov má presne 2^*k* alternatív.
Alternatíva s indexom *i* (počítané od 0) kóduje hodnotu *i* zapísanú na
*k* bitoch, najvýznamnejší bit prvý. Napríklad slot W01 (2 bity,
inkrementácia v hlavičke cyklu `for (i = 0; i < n; …)`):

| Alternatíva | Bity |
|---|---|
| `i++` | 00 |
| `++i` | 01 |
| `i += 1` | 10 |
| `i = i + 1` | 11 |

Bity watermarku sa do slotov rozdeľujú postupne v poradí, v akom sú sloty
uvedené v súbore alternatív: slot s *k* bitmi odoberie ďalších *k* bitov
a zvolí alternatívu s týmto indexom. Ak je watermark kratší než kapacita,
zvyšné bity sa doplnia nulami (nevyužité sloty dostanú alternatívu 0).

## 4. Úloha 1 – alternatívy kódovania

| Slot | Bity | Technika | Alternatívy |
|---|---|---|---|
| W01 | 2 | alternatívny príkaz – inkrementácia | `for (i = 0; i < n; X) {`, kde X je `i++` · `++i` · `i += 1` · `i = i + 1` |
| W02 | 3 | poradie nezávislých príkazov v bloku | 8 z 24 poradí inicializácií `sum`, `evens`, `min`, `max` |
| W03 | 2 | priraďovací operátor, index vs. ukazovateľ | `sum += a[i];` · `sum = sum + a[i];` · `sum = a[i] + sum;` · `sum += *(a + i);` |
| W04 | 2 | ekvivalentné relačné výrazy | `a[i] > max` · `max < a[i]` · `!(a[i] <= max)` · `!(max >= a[i])` |
| W05 | 1 | riadiaca štruktúra | `if (a[i] < min) min = a[i];` · `min = (a[i] < min) ? a[i] : min;` |
| W06 | 2 | aritmetika vs. bitové operácie | `a[i] % 2 == 0` · `(a[i] & 1) == 0` · `!(a[i] % 2)` · `!(a[i] & 1)` |
| W07 | 2 | alternatívny algoritmus výmeny prvkov | pomocná premenná (2 poradia) · XOR výmena (2 poradia) |
| W08 | 2 | spôsob pretypovania | `avg = X;`, kde X je `(double)sum / n` · `sum / (double)n` · `1.0 * sum / n` · `(double)sum / (double)n` |
| W09 | 1 | alternatívna knižničná funkcia | `printf("…\n");` · `puts("…");` |
| W10 | 1 | literál vs. makro knižnice | `return 0;` · `return EXIT_SUCCESS;` |

**Kapacita:** 2 + 3 + 2 + 2 + 1 + 2 + 2 + 2 + 1 + 1 = **18 bitov**.

Prečo sú alternatívy ekvivalentné:

- **W02** – štyri inicializácie sú navzájom nezávislé (žiadna nečíta
  premennú, do ktorej zapisuje iná), preto na ich poradí nezáleží.
- **W06** – test párnosti cez `% 2` aj cez `& 1` dáva rovnaký výsledok aj
  pre záporné čísla (v dvojkovom doplnku).
- **W07** – XOR výmena je bezpečná, lebo sa vymieňajú vždy dva rôzne prvky
  `a[j]` a `a[j + 1]`.
- **W09** – `puts` pridáva znak nového riadka sám, výstup je zhodný
  s `printf("…\n")`.
- **W10** – `EXIT_SUCCESS` je štandardné makro zo `<stdlib.h>` označujúce
  úspešné ukončenie, rovnako ako návratová hodnota 0.

Ekvivalenciu overujú aj automatické testy (kapitola 8).

Alternatívy W01 a W08 obsahujú aj okolitý kód (celú hlavičku cyklu, resp.
celý príkaz priradenia). Samotné `i++` je v programe vo viacerých cykloch
a `sum / (double)n` je časťou alternatívy `(double)sum / (double)n` – bez
kontextu by miesto slotu nebolo jednoznačné (kapitola 5).

### Formát súboru `alternativy.txt`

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

- `@slot <MENO> <POČET_BITOV>` – začiatok slotu (meno slúži len na
  označenie vo výpisoch),
- `@desc` – slovný popis,
- `@alt` – začiatok ďalšej alternatívy (riadky až po ďalšie `@alt` / `@end`),
- `@end` – koniec slotu,
- riadky začínajúce `#` mimo alternatív sú komentáre.

Súbor je vstupom programu, takže alternatívy možno meniť a pridávať bez
zásahu do vkladača. Vkladač pri načítaní skontroluje, že každý slot má
presne 2^*k* alternatív a že žiadna z nich nie je zhodná s inou ani nie je
časťou inej (inak by sa pri čítaní nedali rozlíšiť).

## 5. Úloha 2 – program P

Program P je krátky program v jazyku C. Načíta celé čísla z argumentov
príkazového riadka (ak nie sú zadané, použije predvolené dáta) a vypíše
počet, súčet, minimum, maximum, počet párnych čísel, priemer a vzostupne
zoradenú postupnosť (bubble sort).

Súbor `program_P.c` je **bežný zdrojový kód v C bez akýchkoľvek značiek**
– dá sa priamo preložiť a spustiť. Na miestach pre watermark je v ňom
napísaná vždy alternatíva 0 daného slotu:

```c
    sum = 0;                          /* W02 */
    evens = 0;
    min = a[0];
    max = a[0];
    for (i = 0; i < n; i++) {         /* W01 */
        sum += a[i];                  /* W03 */
        if (a[i] < min)               /* W05 */
            min = a[i];
        if (a[i] > max)               /* W04 */
            max = a[i];
        if (a[i] % 2 == 0)            /* W06 */
            evens++;
    }
    avg = (double)sum / n;            /* W08 */
```

(Komentáre so slotmi sú doplnené len v tejto dokumentácii, v programe nie sú.)
Slot W07 (výmena prvkov) je vo funkcii `bubble_sort`, W09 a W10 vo funkcii
`main`.

**Ako vkladač nájde sloty.** Vkladač rozloží program aj alternatívy na
lexikálne tokeny jazyka C (identifikátory, čísla, reťazce, operátory;
biele znaky a komentáre vynechá) a v programe hľadá postupnosti tokenov
zodpovedajúce alternatívam. Slot je miesto, kde stojí niektorá
z alternatív daného slotu. Program P je „upravený na vkladanie
watermarku“ tým, že:

- každý slot sa v ňom vyskytuje **práve raz** (v podobe ľubovoľnej svojej
  alternatívy),
- sloty sa navzájom neprekrývajú.

Ak to neplatí, vkladač ohlási chybu a vypíše riadky, kde slot našiel.
Umiestnenie slotov ukáže príkaz
`python3 watermark.py info -a alternativy.txt -p program_P.c`
(stĺpec *riadok*).

Keďže sa hľadajú všetky alternatívy, nie iba alternatíva 0, vkladač prijme
aj program, v ktorom už watermark je, a watermark v ňom prepíše.

## 6. Úloha 3 – vkladač watermarku

```
python3 watermark.py embed -n <počet_bitov> -w <bity> \
        -a alternativy.txt -p program_P.c -o program_P_wm.c
```

| Parameter | Význam | Zadanie |
|---|---|---|
| `-n` | počet bitov watermarku (1 … 18) | vstup 1 |
| `-a` | súbor s alternatívami kódovania | vstup 2 |
| `-p` | zdrojový kód programu P (`program_P.c`) | vstup 3 |
| `-w` | samotná sekvencia bitov watermarku, napr. `1011001` | – |
| `-t` | alternatíva k `-w`: text, prevedie sa na bity (8 bitov na bajt UTF-8) | – |
| `-o` | výstupný súbor (inak štandardný výstup) | výstup |
| `-k` | voliteľný tajný kľúč | navyše |
| `-q` | nevypisovať tabuľku rozloženia bitov | – |

Zadanie medzi vstupmi menuje počet bitov; samotné bity watermarku sa
zadávajú parametrom `-w` (alebo `-t`). Počet `-n` sa musí zhodovať s dĺžkou
zadaného watermarku.

**Postup vkladača:**

1. Načíta a skontroluje súbor alternatív.
2. Načíta program P, nájde v ňom sloty a overí, že každý je tam práve raz.
3. Skontroluje, že watermark nie je dlhší ako kapacita.
4. Rozdelí bity do slotov a pre každý slot zvolí alternatívu (kapitola 3).
5. Kód na mieste každého slotu nahradí zvolenou alternatívou; zvyšok
   programu (vrátane formátovania a komentárov) ostane nezmenený.
   Viacriadkové fragmenty odsadí podľa miesta v programe.
6. Overí, že sa vložený watermark dá z výsledku spätne prečítať.
7. Zapíše výsledný zdrojový kód a vypíše tabuľku, ktoré bity padli do
   ktorého slotu a na ktorom riadku slot je.

**Chybové stavy:** watermark dlhší ako kapacita, nezhoda `-n` s dĺžkou
watermarku, chybný súbor alternatív, slot, ktorý sa v programe P nenašiel
alebo sa v ňom vyskytuje viackrát – vkladač vypíše chybu a skončí s nenulovým návratovým kódom.

### Príklad

Vloženie 16-bitového watermarku `0100000101000010` (text `AB`):

```
$ python3 watermark.py embed -n 16 -w 0100000101000010 \
          -a alternativy.txt -p program_P.c -o program_P_wm.c
watermark (16 b): 0100000101000010
slot  bity  pozície  alt  riadok  popis
W01      2  0-1        1      50  Inkrementácia riadiacej premennej cyklu
W02      3  2-4        0      46  Poradie nezávislých inicializačných príkazov
W03      2  5-6        0      51  Akumulácia súčtu
W04      2  7-8        2      53  Podmienka pre nové maximum
W05      1  9          1      52  Aktualizácia minima
W06      2  10-11      0      55  Test párnosti čísla
W07      2  12-13      0      33  Výmena dvoch prvkov poľa
W08      2  14-15      2      58  Výpočet priemeru
W09      1  16         0      74  Výpis hlavičky
W10      1  17         0      90  Návratová hodnota programu
kapacita: 18 bitov
```

Výsledný fragment programu (`priklad/program_P_wm.c`):

```c
    sum = 0;                                  /* W02 = 000 */
    evens = 0;
    min = a[0];
    max = a[0];
    for (i = 0; i < n; ++i) {                 /* W01 = 01  */
        sum += a[i];                          /* W03 = 00  */
        min = (a[i] < min) ? a[i] : min;      /* W05 = 1   */
        if (!(a[i] <= max))                   /* W04 = 10  */
            max = a[i];
        if (a[i] % 2 == 0)                    /* W06 = 00  */
            evens++;
    }
    avg = 1.0 * sum / n;                      /* W08 = 10  */
```

(Komentáre sú doplnené len v tejto dokumentácii; vo výstupe vkladača nie sú.)

Program sa preloží a pracuje rovnako ako s ľubovoľným iným watermarkom:

```
$ gcc -std=c99 -Wall -Wextra -o program_P_wm program_P_wm.c && ./program_P_wm 5 3 8 1 -4
Program P - statistika postupnosti
vstup    : 5 3 8 1 -4
pocet    : 5
sucet    : 13
minimum  : -4
maximum  : 8
parne    : 2
priemer  : 2.600
zoradene : -4 1 3 5 8
```

## 7. Rozšírenia nad rámec zadania

### 7.1 Rozpoznávač

```
$ python3 watermark.py extract -n 16 -t -a alternativy.txt -i program_P_wm.c
0100000101000010
AB
```

Rozpoznávač nájde v programe sloty rovnako ako vkladač, zistí, ktorá
alternatíva je v každom z nich, a zloží bity späť. Ide o **informované
rozpoznávanie** – pomocnou informáciou je súbor alternatív (a prípadne
kľúč). Keďže sa porovnávajú tokeny, je tolerantný voči zmene formátovania
(medzery, odsadenie, zalomenie riadkov) a komentárom.

S parametrom `-p program_P.c` rozpoznávač navyše porovná program
s pôvodným programom P (po nastavení všetkých slotov na alternatívu 0)
a ohlási chybu, ak sa kód líši aj mimo slotov:

```
$ python3 watermark.py extract -n 16 -a alternativy.txt -p program_P.c -i upraveny.c
chyba: program sa od programu P líši aj mimo miest watermarku - nejde o (nezmenenú) kópiu programu P
```

### 7.2 Tajný kľúč

Parameter `-k` pseudonáhodne (podľa kľúča) zmení poradie slotov aj
priradenie hodnôt alternatívam. Bez správneho kľúča sa z programu prečíta
iná sekvencia bitov:

```
$ python3 watermark.py embed -q -n 16 -t AB -k tajne -a alternativy.txt -p program_P.c -o P_key.c
$ python3 watermark.py extract -n 16 -t -k tajne    -a alternativy.txt -i P_key.c
0100000101000010
AB
$ python3 watermark.py extract -n 16    -k zly_kluc -a alternativy.txt -i P_key.c
0010010101100011
```

## 8. Overenie

**Automatické testy** – `python3 test_watermark.py` (15 testov, všetky
prechádzajú). Overujú, že:

- program P je bežný kód bez značiek, všetky sloty sa v ňom nájdu práve raz
  a watermark samých núl dá presne pôvodný program P,
- každá alternatíva každého slotu sa preloží bez varovaní
  (`-Wall -Wextra -pedantic -Werror`) a program dáva rovnaký výstup,
- program s náhodnými watermarkmi (aj s kľúčom) sa správa rovnako,
- vložený watermark sa dá spätne extrahovať, aj po preformátovaní kódu
  a pridaní komentárov,
- do programu s watermarkom sa dá vložiť iný watermark,
- rôzne watermarky dávajú rôzny zdrojový kód,
- vkladač odmietne príliš dlhý watermark a nesprávny počet bitov,
- vkladač odmietne program, v ktorom slot nie je jednoznačný,
- rozpoznávač odhalí zmenu kódu mimo známych alternatív.

**Ukážka krok za krokom** – `./demo.sh` (s parametrom `--no-pause` prebehne
bez zastavovania). Postupne predvedie: alternatívy, program P a nájdené sloty,
vloženie watermarku, rozdiel medzi dvoma watermarkmi, zhodné správanie
preložených programov, extrakciu, kľúč, útok na watermark a kontrolu vstupov.

## 9. Vlastnosti a obmedzenia

- **Typ watermarku:** statický, skrytý, uložený v zdrojovom kóde vo vyššom
  programovacom jazyku; rozpoznávanie je statické (bez spustenia programu)
  a informované.
- **Kapacita:** 18 bitov. Dá sa zvýšiť pridaním ďalších slotov do súboru
  alternatív (a príslušného miesta do programu P) – vkladač netreba meniť.
- **Odolnosť:** watermark prežije zmenu formátovania a komentárov. Neprežije cielený
  útok zámenou príkazov – ak útočník nahradí fragment inou známou
  alternatívou (napr. `++i` za `i++`), program funguje ďalej, ale
  rozpoznávač vráti iné bity bez upozornenia. Ak fragment prepíše spôsobom,
  ktorý medzi alternatívami nie je, rozpoznávač ohlási chybu a watermark sa
  nedá prečítať.
- **Preklad:** watermark je viazaný na zdrojový kód. Optimalizujúci
  prekladač môže ekvivalentné alternatívy preložiť do rovnakého strojového
  kódu, takže v binárnom súbore sa watermark nemusí zachovať.
- **Dôkazná sila:** pri 18 bitoch je pravdepodobnosť náhodnej zhody
  s konkrétnym watermarkom 1 : 262 144.
