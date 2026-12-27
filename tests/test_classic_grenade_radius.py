#!/usr/bin/env python3
"""Check that Classic AI keeps itself and its friends out of its own grenade."""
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
#define OBJ_HANDLE_NULL 0
enum { OBJ_F_NPC_FLAGS, OBJ_F_ITEM_SPELL_1, OBJ_F_LOCATION };
enum { ONF_CHECK_GRENADE = 1, ONF_BACKING_OFF = 2, BASIC_SKILL_THROWING = 0, OGF_IS_GRENADE = 1, OBJ_TM_NPC = 1, AI_PROTECT_NO = 0 };
enum { THROWER = 1, ENEMY, FRIEND, GRENADE };
typedef struct ObjectNode { int64_t obj; struct ObjectNode* next; } ObjectNode;
typedef struct { ObjectNode* head; } ObjectList;
typedef struct { int64_t obj, danger_source; } Ai;
typedef unsigned int ObjectNpcFlags;
static int spell, friend_dist, thrown, asked;
static int obj_field_int32_get(int64_t obj, int field)
{
    if (field == OBJ_F_ITEM_SPELL_1) { assert(obj == GRENADE); return spell; }
    return ONF_CHECK_GRENADE;
}
static void obj_field_int32_set(int64_t obj, int field, unsigned int value) {}
static int64_t obj_field_int64_get(int64_t obj, int field) { return 50; }
static int basic_skill_points_get(int64_t obj, int skill) { return 1; }
static int64_t item_find_first_generic(int64_t obj, unsigned int flags) { return GRENADE; }
static void sub_4ADE00(int64_t obj, int64_t loc, int64_t* block) { *block = 0; }
static ObjectNode node = { FRIEND, NULL };
static void ai_objects_in_radius(int64_t obj, int radius, ObjectList* list, unsigned int flags)
{
    assert(obj == ENEMY);
    list->head = friend_dist <= radius ? &node : NULL;
}
static void object_list_destroy(ObjectList* list) {}
static bool critter_is_dead(int64_t obj) { return false; }
static int ai_check_protect(int64_t source, int64_t target) { return target == FRIEND; }
static void anim_goal_throw_item(int64_t obj, int64_t item, int64_t loc) { thrown++; }
/* Two spells with an area, as grenades have, and one without. */
static int sub_4502B0(int magictech) { asked = magictech; return magictech == 175 ? 2 : magictech == 179 ? 3 : 0; }
""" + function('mt_item.c', 'mt_item_spell_to_magictech_spell') + function('item.c', 'item_weapon_aoe_radius') + function('ai.c', 'ai_use_grenade') + r"""
static bool throws(int item_spell, int distance, int friend)
{
    Ai ai = { THROWER, ENEMY };
    spell = item_spell;
    friend_dist = friend;
    thrown = 0;
    bool result = ai_use_grenade(&ai, distance);
    assert(result == (thrown == 1));
    return result;
}

int main(void)
{
    assert(!throws(175, 2, 99) && throws(175, 3, 99));    /* the thrower's own distance */
    assert(!throws(179, 3, 99) && throws(179, 4, 99));
    assert(!throws(175, 8, 2) && throws(175, 8, 3));      /* a friend beside the target */
    assert(!throws(179, 8, 3) && throws(179, 8, 4));
    assert(asked == 179);
    asked = 0;
    assert(throws(10000, 1, 99) && asked == 0);           /* no spell: no area */
    assert(throws(12, 1, 99) && !throws(12, 0, 99));
    puts("PASS: Classic AI grenades respect their blast radius");
    return 0;
}
"""

with tempfile.TemporaryDirectory(prefix='arcanum-classic-grenade-radius-') as directory:
    path = Path(directory)
    (path / 'test.c').write_text(code)
    subprocess.run([*shlex.split(os.environ.get('CC', 'cc')), '-std=c17', '-Wall', '-Wextra',
                    '-Wno-unused-parameter', '-Wno-sign-compare', str(path / 'test.c'), '-o', str(path / 'test')], check=True)
    subprocess.run([str(path / 'test')], check=True)
