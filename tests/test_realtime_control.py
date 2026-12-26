#!/usr/bin/env python3
"""Switching to real time gives control back to the hero or the chosen companion."""
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
combat = (root / "source/src/game/combat.c").read_text(encoding="utf-8")
party = (root / "source/src/ui/modern_party_control.inc").read_text(encoding="utf-8")


def function(source, signature):
    start = source.index(signature + "\n{")
    return source[start:source.index("\n}\n", start) + 3]


state = re.search(r"static int64_t combat_mode_actor;.*?(?=\nvoid combat_tactical_enable)", combat, re.S).group()
code = r"""
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define OBJ_HANDLE_NULL 0
#define OBJ_F_FLAGS 1
#define OBJ_F_LOCATION 2
#define OF_OFF 1
#define OBJ_TM_NPC 1
#define OBJ_TM_PC 2
#define STAT_PERCEPTION 0
#define LOCATION_GET_X(loc) (loc)
#define LOCATION_GET_Y(loc) (loc)
#define TURN_BASED_KEY "turn"
enum { HERO = 1, GUARD, DOG, WOLF, ACTORS };
enum { INTGAME_MODE_MAIN, INTGAME_MODE_SPELL, INTGAME_MODE_SKILL, INTGAME_MODE_ITEM };
typedef struct { int64_t x1, x2, y1, y2; } LocRect;
typedef struct ObjectNode { int64_t obj; struct ObjectNode* next; } ObjectNode;
static struct { ObjectNode* head; } combat_critter_list;
static ObjectNode nodes[ACTORS], *dword_5FC240;
static int64_t qword_5FC248, party_selected, camera, resumed;
static struct { int count; } paused_turn;
static int dword_5FC250, combat_turn_based, combat_turn_based_active, combat_turn_based_turn, shared_turn_count;
static int combat_perception_range, combat_eye_candies, settings, interrupted;
static bool tactical_enabled = true, companion_ai_enabled, companion_ai_requested, in_combat_reset, fighting, network;
static bool dead[ACTORS], knocked_out[ACTORS], refuse_pause;
static const char* reason;
static void callback(void) {}
static struct { void (*field_4)(void); void (*field_8)(void); } combat_callbacks = { callback, callback };
static void sub_4B7080(void) {}
static int64_t player_get_local_pc_obj(void) { return HERO; }
static bool tig_net_is_active(void) { return network; }
static bool critter_is_dead(int64_t obj) { return dead[obj]; }
static bool critter_is_unconscious(int64_t obj) { return knocked_out[obj]; }
static bool critter_is_active(int64_t obj) { return !dead[obj] && !knocked_out[obj]; }
static bool party_control_member(int64_t obj) { return obj == GUARD || obj == DOG; }
static bool party_can_control(int64_t obj) { return party_control_member(obj) && critter_is_active(obj); }
static bool combat_turn_based_is_active(void) { return combat_turn_based_active; }
static bool combat_is_turn_based(void) { return combat_turn_based; }
static bool combat_realtime_active(void) { return fighting && !combat_turn_based; }
static bool combat_critter_is_combat_mode_active(int64_t obj) { (void)obj; return fighting; }
static int obj_field_int32_get(int64_t obj, int field) { (void)obj; (void)field; return 0; }
static int64_t obj_field_int64_get(int64_t obj, int field) { assert(field == OBJ_F_LOCATION); return obj * 100; }
static void location_origin_set(int64_t loc) { camera = loc; }
static bool dialog_ui_is_in_dialog(int64_t obj) { (void)obj; return false; }
static void dialog_speaker_set(int64_t a, int64_t b) { (void)a; (void)b; }
static void object_hover_obj_set(int64_t obj) { (void)obj; }
static bool modern_party_detached(int64_t obj) { (void)obj; return false; }
static void ai_follower_release(int64_t a, int64_t b) { (void)a; (void)b; }
static int intgame_mode_get(void) { return INTGAME_MODE_MAIN; }
static void intgame_mode_set(int mode) { (void)mode; }
/* An order in progress must survive the switch to real time. */
static bool sub_424070(int64_t obj, int a, int b, int c) { (void)obj; (void)a; (void)b; (void)c; interrupted++; return true; }
static void combat_log_control(int64_t previous, int64_t actor, const char* text) { (void)previous; (void)actor; reason = text; }
static void combat_debug(int64_t obj, const char* text) { (void)obj; (void)text; }
static void expert_ai_reset(void) {}
static bool anim_goal_interrupt_all_for_tb_combat(void) { return true; }
#define tig_debug_printf(...) ((void)0)
static void sub_423FE0(void (*func)(void)) { (void)func; }
static void combat_recalc_perception_range(void) {}
static void object_list_rect(LocRect* rect, int types, void* list) { (void)rect; (void)types; (void)list; combat_critter_list.head = &nodes[HERO]; }
static void sort_combat_list(void) {}
static void object_list_destroy(void* list) { (void)list; combat_critter_list.head = NULL; }
static void animfx_remove(int* list, int64_t obj, int a, int b) { (void)list; (void)obj; (void)a; (void)b; }
static void modern_autosave_after_combat(void) {}
static void settings_set_value(int* where, const char* key, int value) { (void)where; (void)key; (void)value; }
static bool combat_turn_based_begin_turn(int64_t opener);
static bool shared_turn_pause(void) { if (refuse_pause) return false; resumed = dword_5FC240->obj; paused_turn.count = 1; return true; }
int64_t modern_party_selected(void);
bool modern_party_select(int64_t obj);
int64_t combat_input_actor(void);
""" + state + "".join(function(party, name) for name in (
    "int64_t modern_party_selected(void)", "bool modern_party_select(int64_t obj)",
)) + r"""
int64_t combat_input_actor(void)
{
    if (!combat_turn_based_active) return modern_party_selected() ? modern_party_selected() : HERO;
    return dword_5FC240->obj == WOLF ? 0 : dword_5FC240->obj;
}
""" + "static void combat_turn_based_end(void);\nstatic " + function(combat, "bool combat_turn_based_start(int64_t opener)") \
    + "static " + function(combat, "void combat_turn_based_end(void)") \
    + "".join(function(combat, name) for name in (
        "bool sub_4B6C90(bool turn_based)", "static void combat_control_return(int64_t pc, int64_t actor, int64_t chosen)",
        "void combat_turn_based_toggle(void)")) + r"""
static void turn(int64_t obj) { dword_5FC240 = &nodes[obj]; modern_party_selected(); }
static bool combat_turn_based_begin_turn(int64_t opener)
{
    turn(paused_turn.count ? resumed : opener ? opener : HERO);
    paused_turn.count = 0;
    return true;
}
/* As when the first blow starts a fight in turns. */
static void fight(int64_t leader)
{
    if (combat_turn_based_active) combat_turn_based_end();
    memset(dead, 0, sizeof(dead)); memset(knocked_out, 0, sizeof(knocked_out));
    fighting = false; combat_turn_based = true;
    party_selected = leader; paused_turn.count = 0;
    fighting = true;
    assert(combat_turn_based_start(leader));
    interrupted = 0; camera = 0;
}
static int64_t space(void) { combat_turn_based_toggle(); return combat_input_actor(); }
int main(void)
{
    for (int i = 1; i < ACTORS; i++) nodes[i] = (ObjectNode) { i, i + 1 < ACTORS ? &nodes[i + 1] : NULL };

    /* The reported case: it is only the guard's turn. */
    fight(0); turn(GUARD);
    assert(space() == HERO && !party_selected && !combat_turn_based && camera == 100 && !strcmp(reason, "to_realtime"));
    assert(!interrupted);
    /* Back in turns, the guard's round resumes, and leaving it again changes nothing. */
    assert(space() == GUARD && combat_turn_based && resumed == GUARD && combat_mode_actor == HERO);
    assert(space() == HERO);

    /* The hero's own turn leaves the view alone; an enemy's brings it back. */
    fight(0); assert(space() == HERO && !camera);
    fight(0); turn(WOLF); assert(space() == HERO && camera == 100);

    /* A companion chosen before the fight stays in control. */
    fight(GUARD); turn(GUARD); assert(space() == GUARD && !camera);
    fight(GUARD); turn(DOG); assert(space() == GUARD && camera == 200);
    fight(GUARD); turn(WOLF); assert(space() == GUARD);
    /* So does one chosen in real time, across several switches. */
    fight(0); assert(space() == HERO); assert(modern_party_select(GUARD));
    space(); turn(DOG); assert(space() == GUARD);
    space(); turn(WOLF); assert(space() == GUARD);
    /* Playing the hero at that moment keeps the hero. */
    space(); turn(HERO); assert(space() == HERO);
    space(); turn(GUARD); assert(space() == HERO);

    /* A choice that is no longer possible falls back to the hero. */
    fight(GUARD); turn(DOG); dead[GUARD] = true; assert(space() == HERO);
    /* Nobody is stuck with a hero who is down. */
    fight(0); turn(GUARD); knocked_out[HERO] = true; assert(space() == GUARD);
    /* That was no choice: the hero takes over again once back on their feet. */
    assert(space() == GUARD); assert(space() == GUARD); assert(space() == GUARD);
    knocked_out[HERO] = false; assert(space() == HERO);
    fight(0); turn(GUARD); dead[HERO] = true; assert(space() == GUARD);
    fight(DOG); turn(GUARD); knocked_out[HERO] = true; assert(space() == DOG);
    fight(0); turn(WOLF); knocked_out[HERO] = true; assert(space() == HERO);

    /* The end of a fight in turns forgets the choice and frees the hero. */
    fight(0); turn(GUARD); fighting = false; combat_turn_based_end(); assert(combat_input_actor() == HERO);
    fight(GUARD); combat_turn_based_end(); assert(!combat_chosen_actor);

    refuse_pause = true; fight(0); turn(GUARD);
    assert(space() == GUARD && combat_turn_based && !strcmp(reason, "mode_rejected"));
    refuse_pause = false; network = true; assert(space() == GUARD); network = false;
    puts("PASS: real time returns control to the hero or the chosen companion, with downed heroes, enemy turns and round trips");
}
"""

with tempfile.TemporaryDirectory(prefix="arcanum-realtime-control-") as directory:
    path = Path(directory)
    (path / "test.c").write_text(code, encoding="utf-8")
    cc = shlex.split(os.environ.get("CC", "cc"))
    subprocess.run([*cc, "-std=c17", "-Wall", "-Wextra", "-Werror", "test.c", "-o", "test"], cwd=path, check=True)
    subprocess.run([path / "test"], cwd=path, check=True)
