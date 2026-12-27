#!/usr/bin/env python3
"""Check that reputation effects are read as written and pick their own greeting."""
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


source = (GAME / 'reputation.c').read_text()
structs = source[source.index('typedef struct ReputationEffectInfo'):source.index('static bool reputation_parse(')]
names = ['reputation_parse', 'reputation_reaction_adj', 'reputation_pick', 'reputation_check_faction']
if 'bool reputation_parse_numbers(' in source:
    names.insert(0, 'reputation_parse_numbers')

code = r"""
#include <assert.h>
#include <ctype.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define MAX_STRING 2000
#define rep_idx_to_num(idx) ((idx) + 1000)
#define rep_num_to_idx(num) ((num) - 1000)
#define SDL_isspace isspace
#define SDL_isdigit isdigit
enum { OBJ_F_TYPE, OBJ_F_PC_REPUTATION_IDX };
enum { OBJ_TYPE_PC = 15, OBJ_TYPE_NPC };
enum { REACTION_LOVE, REACTION_AMIABLE, REACTION_COURTEOUS, REACTION_NEUTRAL, REACTION_SUSPICIOUS, REACTION_DISLIKE, REACTION_HATRED };
enum { PC = 1, NPC };
typedef int mes_file_handle_t;
typedef struct { int num; char* str; } MesFileEntry;
""" + structs + r"""
static ReputationInfo info[1000], *reputations = info;
static int dword_5FC8B8[1000];
/* The notation of gamerep.mes: factions, then up to five effects. */
static const char* rules[] = {
    "0 0 0, +10 0 0",
    "0 0 0, +15 0 11",
    "0 0 0, +10 0 12, -100 0 13",
    "7 0 0, -25 4 14,-5 6 0",
    "0 0 0,  0 0 0",
    "51 52 53, 20 0 0",
    "0 0 0, +1 1 0, -2 2 0, +3 3 0, -4 4 0, +5 5 0, +6 6 0",
    "0 0 0, +7 9, ",
    "0 0 0",
};
static int warnings, settings, enabled = 1;
#define MODERN_REPUTATIONS_KEY "modern reputations change reactions"
static int settings_get_value(const int* store, const char* key) { assert(store == &settings && !strcmp(key, MODERN_REPUTATIONS_KEY)); return enabled; }
static bool mes_load(const char* path, mes_file_handle_t* file) { *file = 1; return true; }
static bool mes_unload(mes_file_handle_t file) { return true; }
static bool mes_search(mes_file_handle_t file, MesFileEntry* entry)
{
    int index = entry->num - 1000;
    if (index < 0 || index >= (int)(sizeof(rules) / sizeof(rules[0]))) return false;
    entry->str = (char*)rules[index];
    return true;
}
static void tig_debug_printf(const char* format, ...) { warnings++; }
static int held[8], held_count, origin, faction, reaction;
static int obj_field_int32_get(int64_t obj, int field) { return obj == PC ? OBJ_TYPE_PC : OBJ_TYPE_NPC; }
static int obj_arrayfield_length_get(int64_t obj, int field) { return held_count; }
static unsigned int obj_arrayfield_uint32_get(int64_t obj, int field, int index) { assert(index < held_count); return held[index]; }
static int critter_origin_get(int64_t obj) { return origin; }
static int critter_faction_get(int64_t obj) { return faction; }
static int reaction_get(int64_t npc, int64_t pc) { return 0; }
static int reaction_translate(int value) { return reaction; }
static int picks;
static int random_between(int low, int high) { picks = high - low + 1; return high; }
bool reputation_parse(const char* path, int start, int end);
""" + ''.join(function('reputation.c', name) for name in names) + r"""
static void hold(int first, int second, int npc_origin, int npc_faction)
{
    held_count = 0;
    if (first != 0) held[held_count++] = first;
    if (second != 0) held[held_count++] = second;
    origin = npc_origin;
    faction = npc_faction;
}
static int change(int reputation, int npc_origin, int npc_faction)
{
    hold(reputation, 0, npc_origin, npc_faction);
    return reputation_reaction_adj(PC, NPC);
}
static int greeting(int first, int second, int npc_origin, int npc_faction, int mood)
{
    hold(first, second, npc_origin, npc_faction);
    reaction = mood;
    return reputation_pick(PC, NPC);
}

int main(void)
{
    assert(reputation_parse("rules", 1000, 1999));
    assert(change(1000, 3, 4) == 10);
    assert(change(1001, 3, 11) == 15 && change(1001, 11, 3) == 0);
    assert(change(1002, 0, 12) == 10 && change(1002, 0, 13) == -100 && change(1002, 0, 14) == 0);
    assert(change(1003, 4, 14) == -25 && change(1003, 4, 13) == 0 && change(1003, 6, 1) == -5);
    assert(change(1004, 1, 1) == 0);
    assert(change(1005, 1, 1) == 20);
    assert(reputation_check_faction(PC, 51) && reputation_check_faction(PC, 53) && !reputation_check_faction(PC, 50));
    for (int i = 1; i <= 5; i++) assert(change(1006, i, 1) == (i % 2 != 0 ? i : -i));
    assert(change(1006, 6, 1) == 0);
    assert(change(1007, 9, 1) == 7 && change(1007, 8, 1) == 0);
    assert(change(1008, 1, 1) == 0 && info[8].num_effects == 0);
    assert(warnings == 3); /* a sixth effect, a missing number and an empty effect */
    hold(1000, 1002, 0, 13);
    assert(reputation_reaction_adj(PC, NPC) == -90);

    /* The answer names a reputation the hero has and that fits the mood. */
    assert(greeting(1002, 0, 0, 13, REACTION_HATRED) == 1002);
    assert(greeting(1002, 0, 0, 13, REACTION_LOVE) == 0);
    assert(greeting(1000, 1002, 0, 13, REACTION_HATRED) == 1002 && picks == 1);
    assert(greeting(1004, 1001, 0, 11, REACTION_LOVE) == 1001);
    assert(greeting(1000, 1002, 0, 12, REACTION_COURTEOUS) == 1002 && picks == 2);
    assert(greeting(1000, 1002, 0, 12, REACTION_NEUTRAL) == 0);
    assert(greeting(0, 0, 0, 12, REACTION_LOVE) == 0);

    /* Off, the reputations stay in the journal and nobody reacts to them. */
    enabled = 0;
    hold(1000, 1002, 0, 13);
    assert(reputation_reaction_adj(PC, NPC) == 0 && greeting(1002, 0, 0, 13, REACTION_HATRED) == 0);
    puts("PASS: signed reputation effects, origin and faction limits, and greetings");
    return 0;
}
"""

with tempfile.TemporaryDirectory(prefix='arcanum-reputation-reactions-') as directory:
    path = Path(directory)
    (path / 'test.c').write_text(code)
    subprocess.run([*shlex.split(os.environ.get('CC', 'cc')), '-std=c17', '-Wall', '-Wextra',
                    '-Wno-unused-parameter', '-Wno-sign-compare', str(path / 'test.c'), '-o', str(path / 'test')], check=True)
    subprocess.run([str(path / 'test')], check=True)
