#!/usr/bin/env python3
"""A picture that does not exist is loaded once, and never disturbs the others.

The cache is searched by name and stays sorted by name. The substitute for a
missing picture used to be stored as "badart.art" in the place of the missing
name: it was never found again, and it hid its neighbours from the search.
"""
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
art = (root / "source/first_party/tig/src/art.c").read_text()


def function(name):
    start = re.search(rf"^(?:static )?\w+ {name}\([^;\n]*\)\n\{{", art, re.M).start()
    return art[start:art.index("\n}", start) + 2]


load = function("tig_art_cache_entry_load")
load = load[:load.index("    art->system_memory_usage += size;")] + "    tig_art_cache_entries_length++;\n    return true;\n}"
load = load[:load.index("    int type;")] + load[load.index("\n    if (tig_art_cache_entries_length =="):]
harness = r"""
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define TIG_OK 0
#define TIG_ERR_IO 1
#define TIG_MAX_PATH 260
#define REALLOC realloc
#define tig_debug_printf(...) ((void)0)
typedef unsigned int tig_art_id_t;
typedef unsigned int tig_timestamp_t;
typedef size_t art_size_t;
typedef struct { char path[TIG_MAX_PATH]; tig_timestamp_t time; unsigned art_id; int hdr, palette_tbl[1]; } TigArtCacheEntry;
static TigArtCacheEntry* tig_art_cache_entries;
static int tig_art_cache_entries_length, tig_art_cache_entries_capacity, dword_604714, loads;
static tig_timestamp_t tig_ping_timestamp;
static int tig_art_build_path(unsigned id, char* path, size_t size)
{
    snprintf(path, size, "art\\wall\\p%03u.art", id);
    return TIG_OK;
}
static void tig_art_cache_check_fullness(void) {}
/* Every seventh picture is missing. */
static int sub_51B710(unsigned id, const char* path, int* hdr, int* palettes, int flags, art_size_t* size)
{
    (void)palettes; (void)flags;
    loads++;
    *size = 1;
    *hdr = strcmp(path, "art\\badart.art") == 0 ? -1 : (int)id;
    return *hdr != -1 && id % 7 == 0 ? TIG_ERR_IO : TIG_OK;
}
FUNCTIONS
int main(void)
{
    enum { PICTURES = 200 };
    tig_art_cache_entries_capacity = 32;
    tig_art_cache_entries = calloc(32, sizeof(*tig_art_cache_entries));
    dword_604714 = 0;
    for (int round = 0; round < 5; round++) {
        /* 67 and 200 share no factor: every picture, far from the last one. */
        for (unsigned i = 0; i < PICTURES; i++) {
            unsigned id = i * 67 % PICTURES;
            tig_ping_timestamp++;
            int index = sub_51AA90(id);
            assert(index >= 0 && index < tig_art_cache_entries_length);
            assert(tig_art_cache_entries[index].art_id == id);
            assert(tig_art_cache_entries[index].hdr == (id % 7 == 0 ? -1 : (int)id));
        }
        if (round == 0) loads = 0;
    }
    printf("later loads: %d, entries: %d\n", loads, tig_art_cache_entries_length);
    assert(loads == 0 && tig_art_cache_entries_length == PICTURES);
    for (int i = 1; i < tig_art_cache_entries_length; i++)
        assert(strcmp(tig_art_cache_entries[i - 1].path, tig_art_cache_entries[i].path) < 0);
    free(tig_art_cache_entries);
    puts("PASS: missing pictures are loaded once and the cache stays sorted");
}
""".replace("FUNCTIONS", "\n".join((function("tig_art_cache_find"), load, function("sub_51AA90"))))

with tempfile.TemporaryDirectory() as folder:
    source = Path(folder) / "test.c"
    source.write_text(harness)
    subprocess.run([*shlex.split(os.environ.get("CC", "cc")), "-std=c17", "-Wall", "-Wextra", "-Werror",
                    str(source), "-o", str(source.with_suffix(""))], check=True)
    subprocess.run([str(source.with_suffix(""))], check=True)
