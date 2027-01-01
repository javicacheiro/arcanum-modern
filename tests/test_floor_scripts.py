#!/usr/bin/env python3
"""Check that floor scripts keep their changed state and that removed ones stay quiet."""
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile

GAME = Path(__file__).resolve().parents[1] / 'source/src/game'


def function(file, name):
    source = (GAME / file).read_text()
    match = re.search(r'^\w[^\n]*\b' + name + r'\([^;\n]*\)\n\{', source, re.M)
    assert match, name
    return source[match.start():source.index('\n}', match.end()) + 2] + '\n'


script = (GAME / 'script.h').read_text()
structs = script[script.index('typedef struct ScriptHeader'):script.index('typedef struct ScriptInvocation')]

code = r"""
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#define OBJ_HANDLE_NULL 0
#define SAP_USE 1
#define MAX_CACHE_ENTRIES 4
""" + structs + r"""
typedef struct { Script* script; int line; int64_t triggerer_obj, attachee_obj, extra_obj; int attachment_point; } ScriptInvocation;
typedef struct { int64_t loc; Script scr; } TileScript;
static Script stored;
static bool present;
static int executed, saved, mode;
static bool tile_script_get(int64_t loc, TileScript* tile_script)
{
    tile_script->loc = loc;
    tile_script->scr = stored;
    return present && loc == 5;
}
static bool tile_script_set(TileScript* tile_script) { assert(tile_script->loc == 5); stored = tile_script->scr; saved++; return true; }
static bool script_execute(ScriptInvocation* invocation)
{
    assert(invocation->script->num != 0 && invocation->triggerer_obj == 9 && invocation->attachment_point == SAP_USE);
    executed++;
    switch (mode) {
    case 1: invocation->script->num = 0; break;                 /* remove this script */
    case 2: invocation->script->num = 77; break;                /* change to another one */
    case 3: invocation->script->hdr.flags |= 2; break;          /* local flag */
    case 4: invocation->script->hdr.counters += 1 << 8; break;  /* local counter */
    }
    return true;
}

typedef struct { int milliseconds; } DateTime;
typedef struct { int unused; } ScriptFile;
typedef struct { int locks; ScriptFile* code; } PreviewCode; /* WorldEd only. */
static PreviewCode* preview_code(int id) { (void)id; return NULL; }
typedef struct { int script_id, ref_count; DateTime datetime; ScriptFile* file; } ScriptCacheEntry;
static ScriptCacheEntry cache[MAX_CACHE_ENTRIES], *script_cache_entries = cache;
static bool script_editor;
static int now;
static DateTime sub_45A7C0(void) { return (DateTime) { ++now }; }
static int datetime_compare(DateTime* a, DateTime* b) { return a->milliseconds - b->milliseconds; }
static void tig_debug_printf(const char* format, ...) {}
static void cache_remove(int entry) { free(cache[entry].file); cache[entry].script_id = 0; } /* as in the engine: the pointer stays */
static bool cache_add(int entry, int id) { cache[entry] = (ScriptCacheEntry) { .script_id = id, .file = malloc(sizeof(ScriptFile)) }; return true; }
""" + ''.join(function('script.c', name) for name in ('cache_find', 'script_lock', 'script_unlock')) \
    + function('tile_script.c', 'tile_script_exec') + r"""
static void step(int new_mode, Script script)
{
    mode = new_mode;
    stored = script;
    present = true;
    executed = saved = 0;
    tile_script_exec(5, 9);
}

int main(void)
{
    const Script script = { .hdr = { 1, 3 }, .num = 40 };

    step(0, script);
    assert(executed == 1 && saved == 0);
    step(2, script);
    assert(saved == 1 && stored.num == 77 && stored.hdr.flags == 1 && stored.hdr.counters == 3);
    step(3, script);
    assert(saved == 1 && stored.num == 40 && stored.hdr.flags == 3);
    step(4, script);
    tile_script_exec(5, 9);
    assert(saved == 2 && stored.hdr.counters == 3 + (2 << 8));
    step(1, script);
    assert(saved == 1 && stored.num == 0);
    for (int i = 0; i < 3; i++) tile_script_exec(5, 9);
    assert(executed == 1 && saved == 1);
    tile_script_exec(6, 9);
    assert(executed == 1);

    /* Number 0 marks unused cache entries, also emptied ones that keep an old pointer. */
    ScriptFile* file = script_lock(12);
    assert(file != NULL && script_lock(12) == file && cache[0].ref_count == 2);
    script_unlock(12);
    script_unlock(12);
    cache_remove(0);
    assert(script_lock(0) == NULL);
    for (int i = 0; i < MAX_CACHE_ENTRIES; i++) assert(cache[i].script_id == 0 && cache[i].ref_count == 0);
    assert(script_lock(13) != NULL);
    script_unlock(13);
    cache_remove(0);
    puts("PASS: floor scripts keep changes and removal; script number 0 is never locked");
    return 0;
}
"""

with tempfile.TemporaryDirectory(prefix='arcanum-floor-scripts-') as directory:
    path = Path(directory)
    (path / 'test.c').write_text(code)
    subprocess.run([*shlex.split(os.environ.get('CC', 'cc')), '-std=c17', '-Wall', '-Wextra',
                    '-Wno-unused-parameter', '-Wno-sign-compare', str(path / 'test.c'), '-o', str(path / 'test')], check=True)
    subprocess.run([str(path / 'test')], check=True)
