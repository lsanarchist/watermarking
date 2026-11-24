/*
 * Program P - jednoduche statisticke spracovanie postupnosti celych cisel.
 *
 * Program nacita cele cisla z argumentov prikazoveho riadka (ak nie su
 * zadane, pouzije predvolene data), vypocita pocet, sucet, minimum,
 * maximum, pocet parnych cisel a priemer a nakoniec postupnost vzostupne
 * zoradi.
 *
 * Preklad:  gcc -std=c99 -Wall -Wextra -o program_P program_P.c
 */
#include <stdio.h>
#include <stdlib.h>

#define MAX_COUNT 64

static void print_array(const char *label, const int *a, int n)
{
    int i;

    printf("%-9s:", label);
    for (i = 0; i < n; i++)
        printf(" %d", a[i]);
    printf("\n");
}

static void bubble_sort(int *a, int n)
{
    int i, j;

    for (i = 0; i < n - 1; i++) {
        for (j = 0; j < n - 1 - i; j++) {
            if (a[j] > a[j + 1]) {
                {{W07}}
            }
        }
    }
}

static void print_stats(const int *a, int n)
{
    int i, sum, evens, min, max;
    double avg;

    {{W02}}
    for (i = 0; i < n; {{W01}}) {
        {{W03}}
        {{W05}}
        if ({{W04}})
            max = a[i];
        if ({{W06}})
            evens++;
    }
    avg = {{W08}};

    printf("pocet    : %d\n", n);
    printf("sucet    : %d\n", sum);
    printf("minimum  : %d\n", min);
    printf("maximum  : %d\n", max);
    printf("parne    : %d\n", evens);
    printf("priemer  : %.3f\n", avg);
}

int main(int argc, char *argv[])
{
    static const int default_data[] = { 42, -7, 15, 8, 23, 4, -16, 108, 0, 31 };
    int data[MAX_COUNT];
    int n, i;

    {{W09}}
    if (argc > 1) {
        n = 0;
        for (i = 1; i < argc && n < MAX_COUNT; i++)
            data[n++] = (int)strtol(argv[i], NULL, 10);
    } else {
        n = (int)(sizeof default_data / sizeof default_data[0]);
        for (i = 0; i < n; i++)
            data[i] = default_data[i];
    }

    print_array("vstup", data, n);
    print_stats(data, n);
    bubble_sort(data, n);
    print_array("zoradene", data, n);

    {{W10}}
}
