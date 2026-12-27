#!/usr/bin/env python3
"""Check which injuries the journal records and that its page arrays stay in bounds."""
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


ui = (GAME.parent / 'ui/logbook_ui.c').read_text()
start = ui.index('        // Add injury history:')
history = ui[start:ui.index('        // For any injury type that is currently active', start)]
limit = int(re.search(r'static int logbook_ui_entry_ids\[(\d+)\];', ui).group(1))
for array in ('DateTime logbook_ui_entry_datetimes', 'tig_font_handle_t logbook_ui_entry_fonts'):
    assert f'static {array}[{limit}];' in ui
types = (GAME / 'obj.h').read_text()
types = types[types.index('typedef enum ObjectType'):]
types = types[:types.index(';') + 1]

code = r"""
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define OBJ_HANDLE_NULL 0
#define FIRST_INJURY_RECORD_IDX 64
#define SDL_arraysize(a) (sizeof(a) / sizeof((a)[0]))
#define obj_type_is_critter(type) ((type) == OBJ_TYPE_PC || (type) == OBJ_TYPE_NPC)
""" + types + f'\nenum {{ LIMIT = {limit} }};\n' + r"""
enum { OBJ_F_TYPE = 1, OBJ_F_PC_LOGBOOK_EGO_IDX };
enum { HERO = 100, OTHER_PC, NPC };
typedef struct { unsigned int milliseconds; } DateTime;
static unsigned int ego[4 * LIMIT];
static int obj_field_int32_get(int64_t obj, int field)
{
    assert(field == OBJ_F_TYPE);
    if (obj == HERO || obj == OTHER_PC) return OBJ_TYPE_PC;
    return obj == NPC ? OBJ_TYPE_NPC : (int)obj - 1;
}
static unsigned int obj_arrayfield_uint32_get(int64_t obj, int field, int index)
{
    assert(obj == HERO && field == OBJ_F_PC_LOGBOOK_EGO_IDX && index >= 0);
    return index < (int)SDL_arraysize(ego) ? ego[index] : 0;
}
static void obj_arrayfield_uint32_set(int64_t obj, int field, int index, unsigned int value)
{
    assert(obj == HERO && field == OBJ_F_PC_LOGBOOK_EGO_IDX && index >= 64 && index < (int)SDL_arraysize(ego));
    ego[index] = value;
}
static int critter_description_get(int64_t obj, int64_t viewer)
{
    assert(obj == NPC && viewer == HERO); /* only a person has this field */
    return 1234;
}
""" + ''.join(function('logbook.c', name) for name in (
    'logbook_add_injury', 'logbook_find_first_injury', 'logbook_find_next_injury')) + r"""
static struct {
    int ids[LIMIT], guard_ids;
    DateTime datetimes[LIMIT], guard_datetimes;
    int fonts[LIMIT], guard_fonts;
} journal;
#define logbook_ui_entry_ids journal.ids
#define logbook_ui_entry_datetimes journal.datetimes
#define logbook_ui_entry_fonts journal.fonts
static int logbook_ui_entry_count, logbook_ui_font_struck = 7;
static int64_t logbook_ui_obj = HERO;
static void load(void)
{
    int index, desc, injury;
    logbook_ui_entry_count = 9;
""" + history + r"""
}
static void expect(int entry, int desc, int injury)
{
    assert(journal.ids[entry] == desc && (int)journal.datetimes[entry].milliseconds == injury);
    assert(journal.fonts[entry] == logbook_ui_font_struck);
}

int main(void)
{
    load();
    assert(logbook_ui_entry_count == 9);
    logbook_add_injury(HERO, NPC, 0);
    logbook_add_injury(HERO, HERO, 2);
    logbook_add_injury(HERO, OTHER_PC, 3);
    load();
    assert(logbook_ui_entry_count == 12);
    expect(9, 1234, 0);
    expect(10, 30286, 2); /* yourself */
    expect(11, 30287, 3); /* another player */

    /* No attacker, an injured companion, and every object that is not a person. */
    logbook_add_injury(HERO, OBJ_HANDLE_NULL, 1);
    logbook_add_injury(NPC, HERO, 1);
    for (int type = 0; type <= OBJ_TYPE_TRAP; type++) {
        if (!obj_type_is_critter(type)) logbook_add_injury(HERO, type + 1, 1);
    }
    load();
    assert(logbook_ui_entry_count == 12);

    /* A very long history fills the pages and no more. */
    for (int i = 0; i < LIMIT + 50; i++) {
        ego[64 + 2 * i] = i + 1;
        ego[65 + 2 * i] = i % 4;
    }
    journal.guard_ids = journal.guard_fonts = 77;
    journal.guard_datetimes.milliseconds = 77;
    load();
    assert(logbook_ui_entry_count == LIMIT);
    expect(9, 1, 0);
    expect(LIMIT - 1, LIMIT - 9, (LIMIT - 10) % 4);
    assert(journal.guard_ids == 77 && journal.guard_fonts == 77 && journal.guard_datetimes.milliseconds == 77);
    puts("PASS: injuries by NPCs, other players and the hero are recorded; the journal stays in bounds");
    return 0;
}
"""

with tempfile.TemporaryDirectory(prefix='arcanum-injury-journal-') as directory:
    path = Path(directory)
    (path / 'test.c').write_text(code)
    subprocess.run([*shlex.split(os.environ.get('CC', 'cc')), '-std=c17', '-Wall', '-Wextra',
                    '-Wno-unused-parameter', '-Wno-sign-compare', str(path / 'test.c'), '-o', str(path / 'test')], check=True)
    subprocess.run([str(path / 'test')], check=True)
