#!/usr/bin/env bash
# =====================================================================
#  Zadanie 2 - softvérový watermarking: ukážka krok za krokom
#
#  Použitie:   ./demo.sh             po každom kroku čaká na Enter
#              ./demo.sh --no-pause  prebehne bez zastavenia
#
#  Vyžaduje:   python3 (3.8+), gcc
#  Všetky vytvorené súbory idú do dočasného adresára, ktorý sa na konci
#  zmaže - repozitár ostane nezmenený.
# =====================================================================
set -euo pipefail

cd "$(dirname "$0")"

PAUSE=1
[[ "${1:-}" == "--no-pause" ]] && PAUSE=0
[[ -t 0 ]] || PAUSE=0

ALT=alternativy.txt
TPL=program_P.tpl.c
WM="python3 watermark.py"
OUT="$(mktemp -d)"
trap 'rm -rf "$OUT"' EXIT

if [[ -t 1 ]]; then
    B=$'\e[1m'; C=$'\e[36m'; G=$'\e[32m'; Y=$'\e[33m'; N=$'\e[0m'
else
    B=""; C=""; G=""; Y=""; N=""
fi

step() {
    echo
    echo "${B}${C}=====================================================================${N}"
    echo "${B}${C}  KROK $1: $2${N}"
    echo "${B}${C}=====================================================================${N}"
}

say() { echo "${Y}$*${N}"; }

# vypíše príkaz a vykoná ho
run() {
    echo "${G}\$ $*${N}"
    "$@"
}

pause() {
    if [[ $PAUSE -eq 1 ]]; then
        echo
        read -r -p "${B}[Enter = pokračovať]${N} " _
    fi
}

for tool in python3 gcc; do
    command -v "$tool" >/dev/null || { echo "chyba: chýba program '$tool'" >&2; exit 1; }
done

# ---------------------------------------------------------------------
step 1 "Alternatívy kódovania (úloha 1)"
say "Súbor $ALT obsahuje 10 miest (slotov). Každý slot má 2^k sémanticky"
say "ekvivalentných fragmentov kódu, výber jedného z nich nesie k bitov."
echo
run $WM info -a "$ALT" -p "$TPL" | sed -n '1,13p'
echo
say "Príklad - všetky alternatívy slotov W01 a W09:"
$WM info -a "$ALT" | awk '/^\[W01\]/||/^\[W09\]/{p=1} /^\[W02\]/||/^\[W10\]/{p=0} p'
pause

# ---------------------------------------------------------------------
step 2 "Program P pripravený na vkladanie watermarku (úloha 2)"
say "V šablóne $TPL sú miesta pre watermark označené symbolmi {{Wxx}}:"
echo
run grep -n '{{W[0-9]*}}' "$TPL"
pause

# ---------------------------------------------------------------------
step 3 "Vloženie watermarku (úloha 3)"
say "Vstup: počet bitov (-n), alternatívy (-a), program P (-p), watermark (-w)."
say "Výstup: zdrojový kód programu P s vloženým watermarkom (-o)."
say "Vkladáme 16 bitov 0100000101000010 (= text \"AB\"):"
echo
run $WM embed -n 16 -w 0100000101000010 -a "$ALT" -p "$TPL" -o "$OUT/P_AB.c"
echo
say "Tabuľka ukazuje, ktoré bity padli do ktorého slotu a ktorá alternatíva"
say "(stĺpec alt) bola zvolená. Nevyužité sloty dostanú alternatívu 0."
pause

# ---------------------------------------------------------------------
step 4 "Iný watermark = iný zdrojový kód"
say "Vložíme druhý watermark (všetkých 18 bitov) a porovnáme oba výstupy:"
echo
run $WM embed -q -n 18 -w 101101110010011011 -a "$ALT" -p "$TPL" -o "$OUT/P_X.c"
echo
echo "${G}\$ diff P_AB.c P_X.c${N}"
diff "$OUT/P_AB.c" "$OUT/P_X.c" || true
echo
say "Líšia sa iba fragmenty v slotoch - zvyšok programu je rovnaký."
pause

# ---------------------------------------------------------------------
step 5 "Program s watermarkom sa správa rovnako"
say "Oba varianty preložíme bez varovaní a spustíme s rovnakým vstupom:"
echo
run gcc -std=c99 -Wall -Wextra -pedantic -Werror -o "$OUT/P_AB" "$OUT/P_AB.c"
run gcc -std=c99 -Wall -Wextra -pedantic -Werror -o "$OUT/P_X" "$OUT/P_X.c"
echo
echo "${G}\$ ./P_AB 5 3 8 1 -4${N}"
"$OUT/P_AB" 5 3 8 1 -4 | tee "$OUT/out_AB.txt"
"$OUT/P_X" 5 3 8 1 -4 > "$OUT/out_X.txt"
echo
if cmp -s "$OUT/out_AB.txt" "$OUT/out_X.txt"; then
    say "Výstup programu P_X je bajt po bajte zhodný s výstupom P_AB."
else
    echo "CHYBA: výstupy sa líšia!" >&2
    exit 1
fi
pause

# ---------------------------------------------------------------------
step 6 "Rozpoznanie (extrakcia) watermarku - navyše oproti zadaniu"
say "Rozpoznávač zistí, ktorá alternatíva je v každom slote, a zloží bity späť:"
echo
run $WM extract -n 16 -t -a "$ALT" -p "$TPL" -i "$OUT/P_AB.c"
echo
run $WM extract -a "$ALT" -p "$TPL" -i "$OUT/P_X.c"
pause

# ---------------------------------------------------------------------
step 7 "Tajný kľúč - navyše oproti zadaniu"
say "Kľúč (-k) permutuje poradie slotov aj priradenie hodnôt alternatívam."
say "Ten istý watermark \"AB\" vložený s kľúčom \"tajne\":"
echo
run $WM embed -q -n 16 -t AB -k tajne -a "$ALT" -p "$TPL" -o "$OUT/P_key.c"
echo
say "Správny kľúč:"
run $WM extract -n 16 -t -k tajne -a "$ALT" -p "$TPL" -i "$OUT/P_key.c"
echo
say "Nesprávny kľúč - vyjdú iné bity:"
run $WM extract -n 16 -k zly_kluc -a "$ALT" -p "$TPL" -i "$OUT/P_key.c"
pause

# ---------------------------------------------------------------------
step 8 "Útok na watermark"
say "a) Útočník zamení príkaz za inú známu alternatívu (++i -> i++)."
say "   Program funguje ďalej, ale watermark je poškodený:"
echo
echo "${G}\$ sed 's/++i/i++/' P_AB.c > P_utok1.c${N}"
sed 's/++i/i++/' "$OUT/P_AB.c" > "$OUT/P_utok1.c"
run $WM extract -n 16 -a "$ALT" -p "$TPL" -i "$OUT/P_utok1.c"
say "   (pôvodne 0100000101000010)"
echo
say "b) Útočník prepíše fragment spôsobom, ktorý medzi alternatívami nie je."
say "   Rozpoznávač to odhalí a ohlási chybu:"
echo
echo "${G}\$ sed 's/sum += a\\[i\\];/sum -= -a[i];/' P_AB.c > P_utok2.c${N}"
sed 's/sum += a\[i\];/sum -= -a[i];/' "$OUT/P_AB.c" > "$OUT/P_utok2.c"
run $WM extract -n 16 -a "$ALT" -p "$TPL" -i "$OUT/P_utok2.c" || true
pause

# ---------------------------------------------------------------------
step 9 "Kontrola vstupov"
say "Watermark dlhší ako kapacita (18 bitov) vkladač odmietne:"
echo
run $WM embed -n 20 -w 10110111001001101111 -a "$ALT" -p "$TPL" -o "$OUT/P_long.c" || true
echo
say "Rovnako odmietne, ak -n nesedí s dĺžkou zadaného watermarku:"
echo
run $WM embed -n 8 -w 1011 -a "$ALT" -p "$TPL" -o "$OUT/P_bad.c" || true
pause

# ---------------------------------------------------------------------
step 10 "Automatické testy"
say "Testy prekladajú každú alternatívu každého slotu, porovnávajú správanie"
say "programu a overujú, že vložený watermark sa dá spätne prečítať:"
echo
run python3 test_watermark.py

echo
echo "${B}${G}Ukážka dokončená.${N}"
