"""People get up in the morning and go to bed in the evening, also when the bed is close to their place for the day."""
import os
from pathlib import Path
import shlex
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1] / 'source'


def function(path, signature):
    """The production function that starts with this line."""
    text = (ROOT / path).read_text(encoding='utf-8')
    start = text.index(signature + '\n{')
    return text[start:text.index('\n}\n', start) + 3]


code = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#define OBJ_HANDLE_NULL 0
enum { OBJ_F_FLAGS, OBJ_F_LOCATION, OBJ_F_NPC_FLAGS, OBJ_F_NPC_STANDPOINT_DAY, OBJ_F_NPC_STANDPOINT_NIGHT, OBJ_F_SCENERY_WHOS_IN_ME };
enum { OF_OFF = 1, OF_DONTDRAW = 2, ONF_WANDERS = 4, ONF_WANDERS_IN_DARK = 8, ONF_WAYPOINTS_BED = 16 };
typedef struct { int flags, map; int64_t loc, obj; } TeleportData;
enum { NPC = 1, BED = 2, OTHER_BED = 3 };
static int hour, npc_flags, moves, wanders;
static int64_t place, day, night, bed_at[4], in_bed[4];
static bool asleep;
static bool critter_is_sleeping(int64_t obj) { return asleep; }
static int obj_field_int32_get(int64_t obj, int field) { return field == OBJ_F_NPC_FLAGS ? npc_flags : asleep ? OF_DONTDRAW : 0; }
static void obj_field_int32_set(int64_t obj, int field, int value) { assert(field == OBJ_F_NPC_FLAGS); npc_flags = value; }
static int64_t obj_field_int64_get(int64_t obj, int field)
{
    return field == OBJ_F_LOCATION ? place : field == OBJ_F_NPC_STANDPOINT_DAY ? day : night;
}
static int64_t obj_field_handle_get(int64_t bed, int field) { return in_bed[bed]; }
static int64_t critter_leader_get(int64_t obj) { return OBJ_HANDLE_NULL; }
static bool ai_is_day(void) { return hour >= 6 && hour < 21; }
static int datetime_current_hour(void) { return hour; }
static int random_between(int from, int to) { return 2; }
static int map_current_map(void) { return 1; }
static int critter_teleport_map_get(int64_t obj) { return 1; }
static int64_t location_dist(int64_t a, int64_t b) { return llabs(a - b); }
static int64_t ai_find_nearest_bed(int64_t loc)
{
    for (int bed = BED; bed <= OTHER_BED; bed++) if (bed_at[bed] == loc) return bed;
    return OBJ_HANDLE_NULL;
}
static bool critter_enter_bed(int64_t obj, int64_t bed)
{
    if (in_bed[bed] != OBJ_HANDLE_NULL) return false;
    in_bed[bed] = obj; asleep = true;
    return true;
}
static void critter_leave_bed(int64_t obj, int64_t bed)
{
    assert(in_bed[bed] == obj);
    in_bed[bed] = OBJ_HANDLE_NULL; asleep = false; npc_flags &= ~ONF_WAYPOINTS_BED;
}
static void anim_goal_wander(int64_t obj, int64_t loc, int range) { wanders++; }
static void anim_goal_wander_seek_darkness(int64_t obj, int64_t loc, int range) { wanders++; }
static void sub_424070(int64_t obj, int a, int b, int c) { }
static void sub_43E770(int64_t obj, int64_t loc, int a, int b) { place = loc; }
static void teleport_do(TeleportData* data) { assert(0); }
static void ai_move_to(int64_t obj, int64_t loc, int range) { moves++; place = loc; }
static bool ai_get_standpoint(int64_t obj, int64_t* standpoint_ptr);
static void ai_wake_up(int64_t npc_obj);
''' + 'static ' + function('src/game/ai.c', 'void ai_wake_up(int64_t npc_obj)') + 'static ' + function('src/game/ai.c', 'bool ai_get_standpoint(int64_t obj, int64_t* standpoint_ptr)') + \
    'static ' + function('src/game/ai.c', 'bool ai_standpoints_process(int64_t obj, bool a2)') + r'''
static void start(int64_t day_place, int64_t night_place, int64_t bed, int flags)
{
    day = place = day_place; night = night_place; bed_at[BED] = bed; bed_at[OTHER_BED] = -1;
    in_bed[BED] = in_bed[OTHER_BED] = OBJ_HANDLE_NULL;
    asleep = false; npc_flags = flags; moves = wanders = 0;
}
static void at(int new_hour) { hour = new_hour; for (int i = 0; i < 5; i++) ai_standpoints_process(NPC, false); }
int main(void)
{
    /* Every distance of the bed, for people who wander and who do not, on four days. */
    for (int kind = 0; kind < 3; kind++) for (int distance = 1; distance <= 12; distance++) {
        start(100, 100 + distance, 100 + distance, kind == 1 ? ONF_WANDERS : kind == 2 ? ONF_WANDERS_IN_DARK : 0);
        for (int days = 0; days < 4; days++) {
            at(12); assert(!asleep && in_bed[BED] == OBJ_HANDLE_NULL);
            at(23); assert(asleep && in_bed[BED] == NPC);
            at(3); assert(asleep);
        }
    }
    /* A saved game in which somebody already sleeps through the day. */
    start(100, 103, 103, ONF_WANDERS | ONF_WAYPOINTS_BED);
    asleep = true; in_bed[BED] = NPC;
    at(12); assert(!asleep && wanders);
    at(23); assert(asleep);
    /* Waking up when the map is loaded takes one call. */
    hour = 12; ai_standpoints_process(NPC, true); assert(!asleep);
    /* Who has the same bed by day and night, or sleeps elsewhere, is left alone. */
    start(100, 100, 100, 0); at(23); assert(asleep); at(12); assert(asleep);
    start(100, 103, -1, ONF_WANDERS); asleep = true; at(12); assert(asleep && !moves && !wanders);
    /* A bed of somebody else stays theirs, and without a bed nobody sleeps. */
    start(100, 103, 103, ONF_WANDERS); in_bed[BED] = 9; at(23); assert(!asleep && in_bed[BED] == 9 && wanders);
    start(100, 103, -1, ONF_WANDERS); at(23); assert(!asleep && wanders);
    puts("PASS: everybody gets up in the morning and goes to bed in the evening, at every distance of the bed");
}
'''
with tempfile.TemporaryDirectory(prefix='renaissance-wake-after-sleep-') as temporary:
    source, program = Path(temporary) / 'test.c', Path(temporary) / 'test'
    source.write_text(code, encoding='utf-8')
    subprocess.run([*shlex.split(os.environ.get('CC', 'cc')), '-std=c11', '-Wall', '-Wextra', '-Werror',
                    '-Wno-unused-parameter', str(source), '-o', str(program)], check=True)
    subprocess.run([str(program)], check=True)
