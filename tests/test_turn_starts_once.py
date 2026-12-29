#!/usr/bin/env python3
"""Check that ending a turn starts exactly one other turn, also across rounds."""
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
#include <limits.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#define OBJ_HANDLE_NULL 0
#define LOCATION_GET_X(l) (l)
#define LOCATION_GET_Y(l) (l)
#define OBJ_TM_PC 1
#define OBJ_TM_NPC 2
enum { OBJ_F_LOCATION };
typedef struct ObjectNode { int64_t obj; struct ObjectNode* next; } ObjectNode;
typedef struct { ObjectNode* head; } ObjectList;
typedef struct { int64_t x1, y1, x2, y2; } LocRect;
typedef struct { int unused; } DateTime;
typedef struct { bool ended; } SharedTurnMember;
enum { PC = 2, COUNT = 4 };
static ObjectNode nodes[COUNT];
static ObjectList combat_critter_list;
static ObjectNode* dword_5FC240;
static int dword_5FC250, dword_5FC260, dword_5FC264;
static int64_t qword_5FC258, combat_mode_actor;
static int combat_perception_range, combat_action_points, combat_turn_based_turn, shared_turn_count;
static bool combat_turn_based_active, tactical_enabled;
static struct { int count, first, current; int64_t order[COUNT]; } paused_turn;
static bool active[COUNT + 1];
static int started[COUNT + 1], ended, subturns_ended;

static int64_t player_get_local_pc_obj(void) { return PC; }
static int64_t obj_field_int64_get(int64_t obj, int field) { return 0; }
static void combat_recalc_perception_range(void) {}
static void object_list_rect(LocRect* rect, unsigned int flags, ObjectList* list) { list->head = NULL; }
static void object_list_copy(ObjectList* to, ObjectList* from)
{
    for (int i = 0; i < COUNT; i++) nodes[i] = (ObjectNode) { i + 1, i + 1 < COUNT ? &nodes[i + 1] : NULL };
    to->head = nodes;
}
static void object_list_destroy(ObjectList* list) {}
static void sort_combat_list(void) {}
static bool obj_handle_is_valid(int64_t obj) { return obj != 0; }
static bool critter_is_active(int64_t obj) { return active[obj]; }
static bool sub_4B7DC0(int64_t obj) { return false; }
static bool sub_427000(int64_t obj) { return false; }
static void combat_turn_based_add_critter(int64_t obj) {}
static void combat_debug(int64_t obj, const char* text) {}
static void tig_debug_printf(const char* format, ...) {}
static void shared_turn_opening(int64_t obj) {}
static ObjectNode* shared_turn_order(const int64_t* order, int count, int first) { assert(0); return NULL; }
static SharedTurnMember* shared_turn_member(int64_t obj, bool create) { return NULL; }
static void shared_turn_prefer(int64_t obj) {}
static bool shared_turn_next(void) { return false; }
static void sub_45A950(DateTime* datetime, unsigned int ms) {}
static bool timeevent_inc_datetime(DateTime* datetime) { return true; }
static void combat_turn_based_end(void) { ended++; combat_turn_based_active = false; }
static void combat_turn_based_whos_turn_set(int64_t obj) { started[obj]++; combat_action_points = 10; }
static bool combat_check_action_points(int64_t obj, int points) { return true; }
static bool combat_player_controls(int64_t obj) { return obj == PC; }
static void sub_4B7080(void) { assert(0); }
static void combat_turn_based_subturn_end(void) { subturns_ended++; }
bool combat_turn_based_begin_turn(int64_t opener);
void combat_turn_based_end_turn(void);
void combat_turn_based_subturn_start(void);
bool sub_4B7580(ObjectNode* object_node);
""" + ''.join(function('combat.c', name) for name in (
    'sub_4B7580', 'combat_turn_based_subturn_start', 'combat_turn_based_next_subturn',
    'combat_turn_based_end_turn', 'combat_turn_based_begin_turn')) + r"""
/* `current` ends the turn; bit n of `out` marks fighter n + 1 as unable to act. */
static void end_turn_of(int current, unsigned int out)
{
    for (int i = 1; i <= COUNT; i++) {
        active[i] = (out & (1u << (i - 1))) == 0;
        started[i] = 0;
    }
    object_list_copy(&combat_critter_list, NULL);
    combat_turn_based_active = true;
    combat_turn_based_turn = ended = subturns_ended = 0;
    dword_5FC240 = &nodes[current - 1];
    dword_5FC250 = current - 1;
    combat_turn_based_next_subturn();
    assert(subturns_ended == 1);
}

static void expect(int first, int round)
{
    assert(combat_turn_based_turn == round && ended == 0);
    assert(dword_5FC240 != NULL && dword_5FC240->obj == first && dword_5FC250 == first - 1);
    for (int i = 1; i <= COUNT; i++) assert(started[i] == (i == first));
}

int main(void)
{
    end_turn_of(2, 0); expect(3, 0);          /* the next fighter */
    end_turn_of(2, 1 << 2); expect(4, 0);     /* the next one is out cold */
    end_turn_of(4, 0); expect(1, 1);          /* the round is over */
    end_turn_of(3, 1 << 3); expect(1, 1);     /* only an unconscious fighter was left */
    end_turn_of(2, 3 << 2); expect(1, 1);     /* two of them */
    end_turn_of(3, 1 | 1 << 3); expect(2, 1); /* the first of the new round is out cold too */
    end_turn_of(2, 13); expect(2, 1);         /* the hero is the only one who can act */
    end_turn_of(2, 15);                       /* nobody can act: combat ends */
    assert(ended >= 1 && !combat_turn_based_active);
    for (int i = 1; i <= COUNT; i++) assert(started[i] == 0);
    puts("PASS: each turn starts once, within a round and when a new round begins");
    return 0;
}
"""

with tempfile.TemporaryDirectory(prefix='arcanum-turn-starts-once-') as directory:
    path = Path(directory)
    (path / 'test.c').write_text(code)
    subprocess.run([*shlex.split(os.environ.get('CC', 'cc')), '-std=c17', '-Wall', '-Wextra',
                    '-Wno-unused-parameter', '-Wno-sign-compare', str(path / 'test.c'), '-o', str(path / 'test')], check=True)
    subprocess.run([str(path / 'test')], check=True)
