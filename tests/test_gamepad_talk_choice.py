#!/usr/bin/env python3
"""Confirm on a selected person asks whether to talk or attack; nothing else changes."""
from pathlib import Path
import os
import re
import shlex
import subprocess
import tempfile

ui = Path(__file__).resolve().parents[1] / "source/src/ui"
pad = (ui / "modern_gamepad_ui.inc").read_text(encoding="utf-8")
engine = (ui / "intgame.c").read_text(encoding="utf-8")
keys = (ui / "modern_keys.inc").read_text(encoding="utf-8")


def function(source, signature):
    start = source.index(signature + "\n{")
    return source[start:source.index("\n}\n", start) + 3]


# Back closes the choice first, and an open choice takes the buttons of the world.
cancel = function(pad, "static void pad_cancel(void)")
assert cancel.index("pad_talk_choice=-1;") < cancel.index("party_menu_obj=0;")
tick = function(pad, "static void pad_ui_tick(void)")
assert tick.index("pad_cancel();return;") < tick.index("if(!pad_talk_valid())pad_talk_choice=-1;") \
    < tick.index("if(pad_talk_choice>=0){pad_talk_tick(pressed);return;}") < tick.index("pad_cycle_target();")
# Choosing Attack works like holding the key, for that order only and even without a key.
held = function(keys, "bool modern_force_attack_key(void)")
assert held.index("if(pad_force_attack)return true;") < held.index("key_binding[")
order = function(pad, "static void pad_order_target(bool attack)")
assert re.search(r"pad_force_attack=attack;\s+sub_54EA80\(&target\);\s+pad_force_attack=false;", order)

code = r"""
#include <assert.h>
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
typedef uint32_t Uint32;
#define PAD_BUTTON(b) (1u<<(b))
enum { SDL_GAMEPAD_BUTTON_SOUTH, SDL_GAMEPAD_BUTTON_DPAD_UP, SDL_GAMEPAD_BUTTON_DPAD_DOWN, INTGAME_MODE_MAIN=0, INTGAME_MODE_SPELL,
    OBJ_HANDLE_NULL=0, HERO=1, VILLAGER, WOLF, COMPANION, CHEST, OBJ_F_TYPE=0, OBJ_F_FLAGS, OBJ_TYPE_NPC=1, OBJ_TYPE_CONTAINER, OF_DESTROYED=1, OF_OFF=2 };
typedef struct {int64_t obj;bool is_loc;} TargetDescriptor;
static struct {struct {float x,y,length;} left;} gamepad;
static int64_t pad_target,ordered;static int mode,orders,barriers,pad_talk_choice=-1;
static bool fighting,dead,locked=true,forced,pad_force_attack;
static int64_t combat_input_actor(void){return HERO;}
static bool pad_target_locked(void){return locked && pad_target;}
static bool pad_target_valid(int64_t a){(void)a;return pad_target!=0;}
static int intgame_mode_get(void){return mode;}
static bool intgame_attack_mode(int64_t a){(void)a;return fighting;}
static int64_t inven_ui_drag_item_obj_get(void){return 0;}
static bool obj_handle_is_valid(int64_t o){return o>0;}
static int obj_field_int32_get(int64_t o,int f){return f==OBJ_F_FLAGS?0:o==CHEST?OBJ_TYPE_CONTAINER:OBJ_TYPE_NPC;}
static bool critter_is_dead(int64_t o){(void)o;return dead;}
static int64_t critter_pc_leader_get(int64_t o){return o==COMPANION?HERO:0;}
static bool player_is_local_pc_obj(int64_t o){return o==HERO;}
static bool combat_attacks_party(int64_t o,int64_t a){(void)a;return o==WOLF;}
static bool modern_force_attack_key(void){return pad_force_attack;}
static void follow_walk_stop(void){}
static void modern_map_route_cancel_tracking(void){}
static void modern_pad_barrier(void* p){(void)p;barriers++;}
static void modern_pad_log(const char* e,int a,int b){(void)e;(void)a;(void)b;}
static int modern_pad_confirm(void* p){(void)p;return SDL_GAMEPAD_BUTTON_SOUTH;}
""" + function(engine, "static bool intgame_force_attack_allowed(int64_t actor, int64_t target)") \
    + function(engine, "static bool intgame_force_attack_target(int64_t actor, int64_t target)") \
    + function(engine, "bool modern_intgame_talk_or_attack(int64_t actor, int64_t target)") + r"""
static void sub_54EA80(TargetDescriptor* t){assert(!t->is_loc);ordered=t->obj;orders++;forced=intgame_force_attack_target(HERO,t->obj);}
""" + function(pad, "static bool pad_talk_valid(void)") + order + function(pad, "static void pad_talk_tick(Uint32 pressed)") + r"""
/* The end of pad_world_activate, for a selected target. */
static void confirm(void)
{
    int64_t actor=HERO;
""" + pad[pad.index("    if(pad_target_valid(actor)) {\n        if(pad_target_locked() && modern_intgame"):pad.index("    follow_walk_stop();modern_map_route_cancel_tracking();modern_pad_barrier(&gamepad);\n    modern_intgame_gamepad_point(")] + r"""
}
static void select(int64_t who){pad_target=who;ordered=orders=0;forced=false;pad_talk_choice=-1;}
static void press(int b){pad_talk_tick(PAD_BUTTON(b));}
int main(void)
{
    /* Confirm twice talks, as one press did; Down first attacks. */
    select(VILLAGER);confirm();assert(!orders && pad_talk_choice==0 && pad_talk_valid());
    press(SDL_GAMEPAD_BUTTON_SOUTH);assert(orders==1 && ordered==VILLAGER && !forced && pad_talk_choice<0);
    select(VILLAGER);confirm();press(SDL_GAMEPAD_BUTTON_DPAD_DOWN);press(SDL_GAMEPAD_BUTTON_DPAD_DOWN);assert(!orders && pad_talk_choice==1);
    press(SDL_GAMEPAD_BUTTON_SOUTH);assert(orders==1 && forced && !pad_force_attack);
    select(VILLAGER);confirm();gamepad.left.y=1;gamepad.left.length=1;pad_talk_tick(0);assert(pad_talk_choice==1);
    press(SDL_GAMEPAD_BUTTON_DPAD_UP);pad_talk_tick(0);assert(!pad_talk_choice);gamepad.left.y=gamepad.left.length=0;pad_talk_tick(0);
    /* Enemies, fights, spells, companions and things are ordered at once, never forced. */
    select(WOLF);confirm();assert(orders==1 && !forced && pad_talk_choice<0);
    select(COMPANION);confirm();assert(orders==1 && !forced);select(CHEST);confirm();assert(orders==1 && !forced);
    fighting=true;select(VILLAGER);confirm();assert(orders==1 && !forced);fighting=false;
    mode=INTGAME_MODE_SPELL;select(VILLAGER);confirm();assert(orders==1 && !forced);mode=INTGAME_MODE_MAIN;
    /* It closes when the person dies, turns hostile or is no longer selected. */
    select(VILLAGER);confirm();dead=true;assert(!pad_talk_valid());dead=false;fighting=true;assert(!pad_talk_valid());fighting=false;
    locked=false;assert(!pad_talk_valid());locked=true;pad_target=0;assert(!pad_talk_valid());
    puts("PASS: talk or attack with a controller");
}
"""
with tempfile.TemporaryDirectory(prefix="arcanum-talk-choice-") as folder:
    path = Path(folder)
    (path / "test.c").write_text(code, encoding="utf-8")
    subprocess.run([*shlex.split(os.environ.get("CC", "cc")), "-std=c17", "-Wall", "-Wextra", "-Werror",
                    str(path / "test.c"), "-lm", "-o", str(path / "test")], check=True)
    subprocess.run([str(path / "test")], check=True)
