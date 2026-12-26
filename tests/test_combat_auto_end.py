#!/usr/bin/env python3
"""End a fight that started on its own, and only when it is really over."""
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1] / "source/src"
module = re.sub(r'^#include .*\n', '', (root / "game/modern_combat_end.c").read_text(encoding="utf-8"), flags=re.M)
main = (root / "main.c").read_text(encoding="utf-8")
assert main.index("modern_combat_end_tick();") < main.index("modern_autosave_tick();")

code = r"""
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
typedef unsigned tig_timestamp_t;
typedef struct { int value; } AnimID;
typedef struct ObjectNode { int64_t obj; struct ObjectNode* next; } ObjectNode;
typedef struct { ObjectNode* head; } ObjectList;
enum { OBJ_HANDLE_NULL, OBJ_F_TYPE, OBJ_F_NPC_COMBAT_FOCUS, OBJ_TYPE_CONTAINER = 0, OBJ_TYPE_PC, OBJ_TYPE_NPC,
    OBJ_TM_NPC = 1, AG_ANIM_FIDGET = 1, AG_ATTEMPT_ATTACK, AI_KOS_NO = 0, INTGAME_MODE_MAIN = 0 };
enum { HERO = 1, ALLY, WOLF, BANDIT, DOOR, COUNT };
typedef struct { bool dead, out, helpless, surrendered, shit, sees, kos, fidget, busy, attacking, listed; int64_t focus; } Actor;
static Actor a[COUNT];
static ObjectNode nodes[COUNT];
static unsigned now;
static bool armed, turns, network, loading, tactical = true, blocked;
static int mode, exits, stops, kos_checks;
static int64_t turn;
static bool tig_net_is_active(void) { return network; }
static bool gamelib_in_reset(void) { return false; }
static bool gamelib_in_load(void) { return loading; }
static bool gamelib_in_save(void) { return false; }
static int intgame_mode_get(void) { return mode; }
static void tig_timer_now(unsigned* t) { *t = now; }
static unsigned tig_timer_elapsed(unsigned t) { return now - t; }
static int64_t player_get_local_pc_obj(void) { return HERO; }
static bool player_is_local_pc_obj(int64_t o) { return o == HERO; }
static int64_t critter_pc_leader_get(int64_t o) { return o == ALLY ? HERO : 0; }
static bool obj_handle_is_valid(int64_t o) { return o > 0 && o < COUNT; }
static bool obj_type_is_critter(int type) { return type != OBJ_TYPE_CONTAINER; }
static int obj_field_int32_get(int64_t o, int f) { assert(o && f == OBJ_F_TYPE); return o == HERO ? OBJ_TYPE_PC : o == DOOR ? OBJ_TYPE_CONTAINER : OBJ_TYPE_NPC; }
static int64_t obj_field_handle_get(int64_t o, int f) { assert(f == OBJ_F_NPC_COMBAT_FOCUS); return a[o].focus; }
static bool critter_is_dead(int64_t o) { return a[o].dead; }
static bool critter_is_active(int64_t o) { return !a[o].dead && !a[o].out && !a[o].helpless; }
static bool ai_surrendered(int64_t o, int64_t* s) { assert(!s); return a[o].surrendered; }
static bool ai_is_fighting(int64_t o) { return a[o].focus != 0; }
static bool ai_shitlist_has(int64_t o, int64_t pc) { assert(pc == HERO); return a[o].shit; }
static int ai_can_see(int64_t o, int64_t pc) { assert(pc == HERO); return a[o].sees ? 0 : 1000; }
static int ai_check_kos(int64_t o, int64_t pc) { assert(pc == HERO); kos_checks++; return a[o].kos; }
static bool sub_423300(int64_t o, AnimID* id) { id->value = a[o].fidget ? 1 : 2; return a[o].busy || a[o].fidget; }
static bool anim_is_current_goal_type(int64_t o, int goal, AnimID* id)
{ if (id) id->value = 1; return goal == AG_ANIM_FIDGET ? a[o].fidget : a[o].attacking; }
static bool anim_id_is_equal(const AnimID* x, const AnimID* y) { return x->value == y->value; }
static bool combat_tactical_enabled(void) { return tactical; }
static bool combat_critter_is_combat_mode_active(int64_t o) { assert(o == HERO); return armed; }
static bool combat_turn_based_is_active(void) { return armed && turns; }
static int64_t combat_turn_based_whos_turn_get(void) { return turn; }
static int64_t combat_input_actor(void) { return HERO; }
static bool combat_can_exit_combat_mode(int64_t o) { assert(o == HERO); return !blocked; }
static int combat_visibility_actors(int64_t* list, int limit)
{ int n = 0; assert(limit >= COUNT); for (int i = 1; i < DOOR; i++) if (a[i].listed && !a[i].dead) list[n++] = i; return n; }
static void link(ObjectList* l, int first, int last)
{ l->head = NULL; for (int i = last; i >= first; i--) { nodes[i] = (ObjectNode){ i, l->head }; l->head = &nodes[i]; } }
static void object_list_vicinity(int64_t o, int type, ObjectList* l) { assert(o == HERO && type == OBJ_TM_NPC); link(l, ALLY, BANDIT); }
static void object_list_all_followers(int64_t o, ObjectList* l) { assert(o == HERO); link(l, ALLY, ALLY); }
static void object_list_destroy(ObjectList* l) { l->head = NULL; }
static void combat_log_control(int64_t from, int64_t to, const char* why) { assert(from && to == HERO && !strcmp(why, "automatic_exit")); }
static void combat_stop_party_object_attacks(int64_t o) { assert(o == HERO); stops++; }
static void combat_critter_deactivate_combat_mode(int64_t o) { assert(o == HERO && armed); armed = false; exits++; }
""" + module + r"""
static void run(int ms) { for (int t = 0; t < ms; t += 50) { now += 50; modern_combat_end_tick(); } }
static void start(bool tb)
{
    memset(a, 0, sizeof(a)); armed = false; run(300);
    armed = true; turns = tb; turn = HERO; exits = stops = kos_checks = mode = 0;
    a[HERO].listed = a[ALLY].listed = a[WOLF].listed = true;
    a[WOLF].shit = a[WOLF].sees = true; a[WOLF].focus = ALLY;
}
static void ends(void) { run(700); assert(!exits && armed); run(900); assert(exits == 1 && !armed && stops == 1); run(3000); assert(exits == 1); }
static void stays(void) { run(10000); assert(!exits && armed); }
int main(void)
{
    for (int tb = 0; tb < 2; tb++) {
        /* The last opponent dies, gives up or gets away. */
        start(tb); stays(); a[WOLF].dead = true; ends();
        start(tb); run(500); a[WOLF].surrendered = true; ends();
        /* Knocked out is not beaten: the fight goes on until that opponent dies, awake or not. */
        start(tb); run(500); a[WOLF].out = true; stays(); a[WOLF].dead = true; ends();
        start(tb); run(500); a[WOLF].out = true; stays(); a[WOLF].out = false; stays(); a[WOLF].dead = true; ends();
        start(tb); run(500); a[WOLF].out = true; a[WOLF].focus = 0; a[WOLF].sees = false; stays(); a[WOLF].dead = true; ends();
        /* One dead and one knocked out; a companion finishing off a victim who holds no grudge. */
        start(tb); a[BANDIT] = (Actor){ .listed = true, .out = true, .shit = true }; a[WOLF].dead = true; stays();
        a[BANDIT].dead = true; ends();
        start(tb); run(500); a[WOLF] = (Actor){ .listed = true, .out = true }; a[ALLY].focus = WOLF; stays();
        a[WOLF].dead = true; ends();
        /* The player can still leave with someone knocked out. */
        start(tb); run(500); a[WOLF].out = true; stays(); armed = false; run(3000); assert(!exits && !stops);
        start(tb); run(500); a[WOLF] = (Actor){ 0 }; ends();
        /* One-blow kills are never seen as a threat, but still a fight. */
        start(tb); a[WOLF].dead = true; stays(); modern_combat_end_engaged(ALLY, WOLF); run(1600); assert(exits == 1);
        start(tb); a[WOLF].dead = true; modern_combat_end_engaged(HERO, DOOR); modern_combat_end_engaged(WOLF, BANDIT);
        modern_combat_end_engaged(HERO, ALLY); modern_combat_end_engaged(HERO, 0); stays();
        /* Chosen by the player: stays, whoever was fought. Left and drawn in again: ends. */
        start(tb); modern_combat_end_manual(true); modern_combat_end_engaged(HERO, WOLF); run(500); a[WOLF].dead = true; stays();
        modern_combat_end_manual(false); a[WOLF].dead = false; run(500); a[WOLF].dead = true; ends();
        /* Someone else is still in it, or joins during the pause. */
        start(tb); a[BANDIT] = (Actor){ .listed = true, .shit = true, .sees = true, .focus = HERO }; a[WOLF].dead = true; stays();
        a[BANDIT].dead = true; run(700); a[BANDIT].dead = false; run(300); a[BANDIT].dead = true; ends();
        /* A paralyzed opponent is not a beaten one. */
        start(tb); a[WOLF].focus = 0; a[WOLF].sees = false; a[WOLF].helpless = true; stays();
        /* About to attack on sight; a bystander is not. */
        start(tb); run(500); a[WOLF].dead = true; a[BANDIT] = (Actor){ .listed = true, .sees = true, .kos = true }; stays();
        assert(kos_checks && kos_checks <= 11); a[BANDIT].kos = false; run(1600); assert(exits == 1);
        /* Fighting between others does not hold the party. */
        start(tb); run(500); a[WOLF].dead = true; a[BANDIT] = (Actor){ .listed = true, .focus = WOLF }; ends();
        /* Wait for the party's own attacks, open panels, recovery and native refusals. */
        start(tb); run(500); a[WOLF].dead = true; a[HERO].attacking = true; stays(); a[HERO].attacking = false;
        a[ALLY].attacking = true; stays(); a[ALLY].attacking = false; mode = 3; stays(); mode = 0;
        a[HERO].helpless = true; stays(); a[HERO].helpless = false; blocked = true; stays(); blocked = false;
        network = true; stays(); network = false; loading = true; stays(); loading = false; run(1600); assert(exits == 1);
        /* A companion's attack on a door is no reason to stay. */
        start(tb); run(500); a[WOLF].dead = true; a[ALLY].focus = DOOR; ends();
        /* A save loaded during a fight ends with it; without one it stays. */
        start(tb); modern_combat_end_reset(); a[WOLF].dead = true; stays(); a[WOLF].dead = false; run(500); a[WOLF].dead = true; ends();
    }
    /* Running away: still in the initiative bar, or out of sight in real time. */
    start(true); run(500); a[WOLF].focus = 0; a[WOLF].sees = false; stays(); a[WOLF].listed = false; ends();
    start(false); run(500); a[WOLF].focus = 0; a[WOLF].sees = false; ends();
    /* Finish the running move or attack of the current turn; idling is fine. */
    start(true); run(500); a[WOLF].dead = true; a[HERO].busy = true; stays(); a[HERO].busy = false; a[HERO].fidget = true; ends();
    puts("PASS: automatic end in both modes; manual combat, doors, joiners, helpless, knocked-out and fleeing foes, panels and loads respected");
}
"""

with tempfile.TemporaryDirectory(prefix="arcanum-combat-end-") as directory:
    path = Path(directory)
    (path / "test.c").write_text(code, encoding="utf-8")
    cc = shlex.split(os.environ.get("CC", "cc"))
    subprocess.run([*cc, "-std=c17", "-Wall", "-Wextra", "-Werror", "test.c", "-o", "test"], cwd=path, check=True)
    subprocess.run([path / "test"], cwd=path, check=True)
