#!/usr/bin/env python3
"""Check that a missed projectile stops at a wall on its way."""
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


flags = '\n'.join(re.findall(r'#define OBJ_TRAVERSAL_\w+ \w+', (GAME / 'object.h').read_text()))
flags += '\n' + '\n'.join(re.findall(r'#define OF_\w+ +\w+|#define OSF_PASSWALLED +\w+', (GAME / 'obj_flags.h').read_text()))

code = r"""
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define OBJ_HANDLE_NULL 0
#define CF_RANGED 0x200
#define OBJ_TM_WALL 1
#define OBJ_TM_PORTAL 2
#define OBJ_TM_CRITTER 0x18000
#define obj_type_is_critter(type) ((type) == OBJ_TYPE_NPC)
""" + flags + r"""
typedef unsigned int tig_art_id_t;
enum { OBJ_F_TYPE, OBJ_F_LOCATION, OBJ_F_CURRENT_AID, OBJ_F_FLAGS, OBJ_F_SPELL_FLAGS, OBJ_F_PROJECTILE_FLAGS_COMBAT, OBJ_F_PROJECTILE_FLAGS_COMBAT_DAMAGE, OBJ_F_PROJECTILE_PARENT_WEAPON, OBJ_F_PROJECTILE_HIT_LOC };
enum { OBJ_TYPE_WALL, OBJ_TYPE_PORTAL, OBJ_TYPE_SCENERY, OBJ_TYPE_WEAPON = 5, OBJ_TYPE_NPC = 16 };
enum { HIT_LOC_TORSO, DAMAGE_TYPE_NORMAL = 0, AI_ATTEMPT_OPEN_PORTAL_OK = 0 };
enum { SAP_HIT, SAP_MISS, SAP_CRITICAL_HIT, SAP_CRITICAL_MISS };
enum { ARCHER = 1, VICTIM, BYSTANDER, BARRIER, TREE, BOW, ARROW, COUNT };
enum { PLAIN = 0, WINDOW = 10, OPEN = 1 };
typedef struct ObjectNode { int64_t obj; struct ObjectNode* next; } ObjectNode;
typedef struct { ObjectNode* head; } ObjectList;
typedef struct {
    unsigned int flags, dam_flags;
    int64_t field_28, weapon_obj, target_obj;
    int dam[5], hit_loc, skill;
} CombatContext;
/* A row of tiles. The shot starts on 1 and flies to the right past the victim on 4. */
static struct { int type; int64_t loc; int art, flags; } objects[COUNT] = {
    [ARCHER] = { OBJ_TYPE_NPC, 0, 0, 0 }, [VICTIM] = { OBJ_TYPE_NPC, 4, 0, 0 },
    [BYSTANDER] = { OBJ_TYPE_NPC, -1, 0, 0 }, [BARRIER] = { OBJ_TYPE_WALL, -1, 5, 0 },
    [TREE] = { OBJ_TYPE_SCENERY, -1, 0, 0 }, [BOW] = { OBJ_TYPE_WEAPON, -1, 0, 0 }, [ARROW] = { 6, 1, 0, 0 },
};
static int64_t struck;
static int ended, piece, chance;
static int obj_field_int32_get(int64_t obj, int field)
{
    assert(obj > 0 && obj < COUNT);
    switch (field) {
    case OBJ_F_TYPE: return objects[obj].type;
    case OBJ_F_CURRENT_AID: return objects[obj].art;
    case OBJ_F_FLAGS: return objects[obj].flags;
    case OBJ_F_PROJECTILE_FLAGS_COMBAT: assert(obj == ARROW); return objects[ARROW].flags;
    }
    return 0;
}
static void obj_field_int32_set(int64_t obj, int field, unsigned int value) { assert(obj == ARROW && field == OBJ_F_PROJECTILE_FLAGS_COMBAT); objects[ARROW].flags = value; }
static int64_t obj_field_int64_get(int64_t obj, int field) { assert(obj > 0 && obj < COUNT && field == OBJ_F_LOCATION); return objects[obj].loc; }
static int64_t obj_field_handle_get(int64_t obj, int field) { return BOW; }
static int64_t location_dist(int64_t a, int64_t b) { return a > b ? a - b : b - a; }
static int location_rot(int64_t a, int64_t b) { assert(a != b); return b > a ? 5 : 1; }
static bool location_in_dir(int64_t loc, int dir, int64_t* out)
{
    assert(loc >= 0 && loc < 100 && (dir == 1 || dir == 5)); /* a tile, not an object handle */
    *out = dir == 5 ? loc + 1 : loc - 1;
    return true;
}
static int tig_art_id_rotation_get(tig_art_id_t art) { return (int)art; }
static int tig_art_wall_id_p_piece_get(tig_art_id_t art) { return piece; }
static int tig_art_id_damaged_get(tig_art_id_t art) { return 0; }
static bool portal_is_open(int64_t obj) { return piece == OPEN; }
static int ai_attempt_open_portal(int64_t obj, int64_t portal, int dir) { assert(0); return 0; }
static bool tile_is_soundproof(int64_t loc) { return false; }
static ObjectNode nodes[2][COUNT];
static void object_list_location(int64_t loc, unsigned int types, ObjectList* list)
{
    static int turn;
    ObjectNode* pool = nodes[turn ^= 1];
    int count = 0;
    list->head = NULL;
    for (int i = ARCHER; i <= TREE; i++) {
        bool barrier = objects[i].type == OBJ_TYPE_WALL || objects[i].type == OBJ_TYPE_PORTAL;
        if (objects[i].loc != loc) continue;
        if (types == (OBJ_TM_WALL | OBJ_TM_PORTAL) && !barrier) continue;
        if (types == OBJ_TM_CRITTER && objects[i].type != OBJ_TYPE_NPC) continue;
        pool[count] = (ObjectNode) { i, list->head };
        list->head = &pool[count++];
    }
}
static void object_list_destroy(ObjectList* list) {}
static bool critter_is_dead(int64_t obj) { return false; }
static int random_between(int low, int high) { return chance; }
static void tig_debug_printf(const char* format, ...) {}
static void object_set_blit_scale(int64_t obj, int scale) {}
static bool object_script_execute(int64_t a, int64_t b, int64_t c, int point, int line) { return true; }
static void mt_item_notify_parent_attacks_loc(int64_t attacker, int64_t weapon, int64_t loc) {}
static void sub_4B2210(int64_t attacker, int64_t target, CombatContext* combat) { memset(combat, 0, sizeof(*combat)); combat->target_obj = target; }
static int item_weapon_skill(int64_t obj) { return 0; }
static int item_throwing_distance(int64_t obj, int64_t thrower) { return 12; }
static int item_weapon_range(int64_t obj, int64_t user) { return 12; }
static void sub_4B2690(int64_t obj, int64_t a, int64_t b, CombatContext* combat, bool c) { ended++; }
static void sub_4B2F60(CombatContext* combat) { struck = combat->target_obj; }
static void combat_process_taunts(CombatContext* combat) {}
static int combat_play_hit_fx(CombatContext* combat) { return 0; }
int object_calc_traversal_cost_func(int64_t obj, int64_t loc, int rot, int orig_rot, unsigned int flags, int64_t* block_obj_ptr, int* block_obj_type_ptr, bool* is_window_ptr);
""" + function('object.c', 'object_calc_traversal_cost') + function('object.c', 'object_calc_traversal_cost_func') \
    + function('combat.c', 'sub_4B2870') + r"""
/* Returns the tile where the shot ended. `side` 5 is the far edge of the barrier's tile, 1 the near one. */
static int shoot(unsigned int kind, int barrier, int side, int bystander)
{
    objects[ARROW].flags = kind;
    objects[BARRIER].loc = barrier;
    objects[BARRIER].art = side;
    objects[BYSTANDER].loc = bystander;
    struck = ended = 0;
    for (int64_t loc = 1; loc < 20; loc++) {
        objects[ARROW].loc = loc;
        sub_4B2870(ARCHER, VICTIM, 4, ARROW, (int)loc, loc + 1, 0);
        if (ended) break;
    }
    assert(ended == 1);
    return (int)objects[ARROW].loc;
}

int main(void)
{
    enum { MISS = 0, SCATTERED = 0x20, HIT = 0x02, NOWHERE = -1 };

    chance = 1; /* a bystander is hit for certain */
    assert(shoot(HIT, NOWHERE, 5, NOWHERE) == 4 && struck == VICTIM);
    assert(shoot(MISS, NOWHERE, 5, NOWHERE) == 13 && struck == 0);
    assert(shoot(MISS, 6, 5, 8) == 6 && struck == BARRIER);      /* nobody behind the wall is hit */
    assert(shoot(MISS, 7, 1, 8) == 6 && struck == BARRIER);
    assert(shoot(MISS, 6, 5, 6) == 6 && struck == BARRIER);
    assert(shoot(MISS, 6, 5, 5) == 5 && struck == BYSTANDER);    /* in front of it they still are */
    assert(shoot(SCATTERED, 2, 5, NOWHERE) == 2 && struck == BARRIER);

    /* A miss does not become a sure hit on whoever is next on the way. */
    chance = 3;
    assert(shoot(MISS, NOWHERE, 5, 6) == 13 && struck == 0);
    assert(shoot(SCATTERED, NOWHERE, 5, 3) == 13 && struck == 0);
    objects[TREE].loc = 7;
    assert(shoot(MISS, NOWHERE, 5, NOWHERE) == 13 && struck == 0);
    objects[TREE].loc = NOWHERE;

    /* Windows and open doors let it pass, closed doors do not. */
    piece = WINDOW;
    assert(shoot(MISS, 6, 5, NOWHERE) == 13 && struck == 0);
    objects[BARRIER].type = OBJ_TYPE_PORTAL;
    piece = OPEN;
    assert(shoot(MISS, 6, 5, NOWHERE) == 13 && struck == 0);
    piece = PLAIN;
    assert(shoot(MISS, 6, 5, NOWHERE) == 6 && struck == BARRIER);
    puts("PASS: missed shots stop at walls and closed doors and hit nobody by that check");
    return 0;
}
"""

with tempfile.TemporaryDirectory(prefix='arcanum-missed-shots-') as directory:
    path = Path(directory)
    (path / 'test.c').write_text(code)
    subprocess.run([*shlex.split(os.environ.get('CC', 'cc')), '-std=c17', '-Wall', '-Wextra',
                    '-Wno-unused-parameter', '-Wno-sign-compare', str(path / 'test.c'), '-o', str(path / 'test')], check=True)
    subprocess.run([str(path / 'test')], check=True)
