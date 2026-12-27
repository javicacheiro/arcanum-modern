#!/usr/bin/env python3
"""Check that effects are found on their own character and spell projectiles get light and sound."""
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


code = r"""
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define ASSERT(x) assert(x)
#define OBJ_HANDLE_NULL 0
#define TIG_OK 0
#define TIG_ART_ID_INVALID ((tig_art_id_t)-1)
#define PRIORITY_HIGHEST 6
enum { AG_EYE_CANDY = 60, AG_OTHER };
enum { AGDATA_SPELL_DATA, AGDATA_ANIM_ID, AGDATA_COUNT };
enum { MAGICTECH_EYE_CANDY_TYPE_PROJECTILE = 1 };
typedef unsigned int tig_art_id_t;
typedef unsigned int tig_color_t;
typedef struct { int slot_num, unique_id, field_8; } AnimID;
typedef struct { int type; struct { int data; } params[AGDATA_COUNT]; } AnimGoalData;
typedef struct {
    AnimID id;
    unsigned int flags;
    int64_t anim_obj;
    int current_goal;
    AnimGoalData goals[8];
    AnimGoalData* cur_stack_data;
} AnimRunInfo;
static AnimRunInfo anim_run_info[216];
static int stopped;
static bool anim_interrupt(AnimID* id, int priority)
{
    assert(id->slot_num != -1);
    stopped = id->slot_num;
    anim_run_info[stopped].flags = 0;
    id->slot_num = -1;
    return true;
}
static bool tig_net_is_active(void) { return false; }
static unsigned int tig_art_num_get(tig_art_id_t art_id) { return art_id >> 8; }
bool anim_find_next_of_type(int64_t obj, int type, AnimID* anim_id);

typedef struct { int spell; } MagicTechRunInfo;
typedef struct { tig_art_id_t light_art_id; tig_color_t light_color; int sound; } AnimFxListEntry;
static int spell_eye_candies;
static MagicTechRunInfo cast = { 16 };
static AnimFxListEntry effect;
static int64_t lit, heard;
static bool magictech_id_to_run_info(int id, MagicTechRunInfo** info) { *info = &cast; return id == 3; }
static bool animfx_id_get(int* list, int index, AnimFxListEntry** entry) { assert(index == 97); *entry = &effect; return true; }
static int tig_art_exists(tig_art_id_t art_id) { return art_id != TIG_ART_ID_INVALID ? TIG_OK : 1; }
static void object_set_light(int64_t obj, unsigned int flags, tig_art_id_t art_id, tig_color_t color)
{
    assert(obj != 0 && flags == 0x20 && art_id == 5 && color == 6);
    lit = obj;
}
static void gsound_play_sfx_on_obj(int sound, int loops, int64_t obj) { assert(sound == 12024 && loops == 1); heard = obj; }
""" + ''.join(function(file, name) for file, name in (
    ('anim.c', 'anim_id_init'), ('anim.c', 'anim_id_is_equal'),
    ('anim_private.c', 'anim_find_first'), ('anim_private.c', 'anim_find_next'),
    ('anim_private.c', 'anim_find_first_of_type'), ('anim_private.c', 'anim_find_next_of_type'),
    ('anim.c', 'anim_eye_candy_interrupt'), ('anim.c', 'anim_eye_candy_is_active'),
    ('magictech.c', 'sub_458C00'))) + r"""
enum { MAGE = 11, TARGET, NOBODY };
static void play(int slot, int64_t obj, int type, tig_art_id_t art_id, int spell)
{
    AnimRunInfo* info = &anim_run_info[slot];
    memset(info, 0, sizeof(*info));
    info->id.slot_num = slot;
    info->id.unique_id = 1000 + slot;
    info->flags = 1;
    info->anim_obj = obj;
    info->goals[0].type = type;
    info->goals[0].params[AGDATA_SPELL_DATA].data = spell;
    info->goals[0].params[AGDATA_ANIM_ID].data = art_id;
}
static void reset(void)
{
    for (int i = 0; i < 216; i++) {
        memset(&anim_run_info[i], 0, sizeof(anim_run_info[i]));
        anim_run_info[i].id.slot_num = -1;
        anim_run_info[i].current_goal = -1;
    }
    stopped = -1;
}

int main(void)
{
    AnimID id;
    const tig_art_id_t art_id = 7 << 8;

    /* The same spell on two characters; the first one holds slot 0. */
    reset();
    play(0, MAGE, AG_EYE_CANDY, art_id, 3);
    assert(!anim_find_first_of_type(TARGET, AG_EYE_CANDY, &id));
    assert(!anim_find_first_of_type(TARGET, AG_EYE_CANDY, NULL));
    assert(!anim_eye_candy_is_active(TARGET, art_id, 3) && anim_eye_candy_is_active(MAGE, art_id, 3));
    play(1, TARGET, AG_EYE_CANDY, art_id, 3);
    assert(anim_eye_candy_is_active(TARGET, art_id, 3));
    anim_eye_candy_interrupt(TARGET, art_id, 3);
    assert(stopped == 1 && anim_eye_candy_is_active(MAGE, art_id, 3));

    /* Neighbouring slots of others are passed over, in slot order. */
    reset();
    play(4, TARGET, AG_OTHER, art_id, 3);
    play(5, TARGET, AG_EYE_CANDY, 8 << 8, 3);
    play(6, MAGE, AG_EYE_CANDY, art_id, 3);
    play(215, TARGET, AG_EYE_CANDY, art_id, 3);
    assert(anim_find_first_of_type(TARGET, AG_EYE_CANDY, &id) && id.slot_num == 5);
    assert(anim_find_next_of_type(TARGET, AG_EYE_CANDY, &id) && id.slot_num == 215);
    assert(!anim_find_next_of_type(TARGET, AG_EYE_CANDY, &id));
    anim_eye_candy_interrupt(NOBODY, art_id, 3);
    assert(stopped == -1);
    anim_eye_candy_interrupt(TARGET, art_id, 3);
    assert(stopped == 215);

    /* An effect that is already ending no longer counts, in slot 0 as elsewhere. */
    reset();
    play(0, TARGET, AG_EYE_CANDY, art_id, 3);
    anim_run_info[0].flags = 3;
    assert(!anim_eye_candy_is_active(TARGET, art_id, 3));

    /* A new projectile gets the light and the launch sound of its spell. */
    effect = (AnimFxListEntry) { 5, 6, 12024 };
    sub_458C00(3, 42);
    assert(lit == 42 && heard == 42);
    lit = heard = 0;
    sub_458C00(-1, 42); /* an arrow */
    assert(lit == 0 && heard == 0);
    sub_458C00(3, OBJ_HANDLE_NULL);
    assert(lit == 0 && heard == 0);
    effect = (AnimFxListEntry) { TIG_ART_ID_INVALID, 0, -1 }; /* a spell with neither */
    sub_458C00(3, 42);
    assert(lit == 0 && heard == 0);
    puts("PASS: effects belong to their character; spell projectiles get light and sound");
    return 0;
}
"""

with tempfile.TemporaryDirectory(prefix='arcanum-spell-effects-') as directory:
    path = Path(directory)
    (path / 'test.c').write_text(code)
    subprocess.run([*shlex.split(os.environ.get('CC', 'cc')), '-std=c17', '-Wall', '-Wextra',
                    '-Wno-unused-parameter', '-Wno-sign-compare', str(path / 'test.c'), '-o', str(path / 'test')], check=True)
    subprocess.run([str(path / 'test')], check=True)
