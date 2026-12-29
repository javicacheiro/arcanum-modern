#!/usr/bin/env python3
"""Check which companions set off at once after a guide in fast travel."""
from pathlib import Path
import os
import shlex
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
source = (root / "source/src/ui/modern_party_catch_up.inc").read_text()
code = r"""
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
typedef uint64_t Uint64;
#define OBJ_HANDLE_NULL 0
/* 1 is the hero, 7 and 8 are companions, 8 of 7. */
enum {OBJ_F_TYPE,OBJ_F_NPC_FLAGS,OBJ_F_CURRENT_AID,OBJ_TYPE_NPC=9,ONF_AI_WAIT_HERE=1,ENCUMBRANCE_LEVEL_SIGNIFICANT=4};
enum {TIG_ART_ANIM_STAND,TIG_ART_ANIM_WALK,TIG_ART_ANIM_RUN=6};
static int distance=5,npc_flags,pose,fatigue=10,encumbrance,follows;
static bool detached,active=true,paused,dialog;
static int64_t selected=1,guide=1;
static Uint64 ticks=100;
static Uint64 SDL_GetTicks(void){return ticks;}
static int64_t player_get_local_pc_obj(void){return 1;}
static int64_t critter_leader_get(int64_t obj){return obj==8?7:obj==7?1:0;}
static int64_t modern_party_follow_target(int64_t obj,int64_t leader){return obj==selected||detached?0:obj==1||leader==1?selected:leader;}
static int64_t anim_pace_guide(int64_t obj,int64_t followed){(void)obj;assert(followed);return guide;}
static int object_dist(int64_t a,int64_t b){assert(a!=b);return distance;}
static bool critter_is_active(int64_t obj){(void)obj;return active;}
static int critter_fatigue_current(int64_t obj){(void)obj;return fatigue;}
static int critter_encumbrance_level_get(int64_t obj){(void)obj;return encumbrance;}
static int obj_field_int32_get(int64_t obj,int field){return field==OBJ_F_TYPE?(obj==1?0:OBJ_TYPE_NPC):field==OBJ_F_NPC_FLAGS?npc_flags:pose;}
static int tig_art_id_anim_get(int art){return art;}
static bool anim_goal_follow_obj(int64_t obj,int64_t target){assert(target==(obj==8?7:selected));follows++;return true;}
static bool sub_45B300(void){return paused;}
static bool dialog_ui_is_local_pc_in_dialog(void){return dialog;}
""" + source + r"""
/* Waits out the check interval, then counts who was told to follow. */
static int follow_tick(void){
    ticks+=PARTY_CATCH_UP_CHECK_MS;follows=0;modern_party_catch_up_tick((int64_t[]){7,8},2);return follows;
}
int main(void){
    /* Idle companions set off at once, not at their next heartbeat. */
    assert(follow_tick()==2);follows=0;modern_party_catch_up_tick((int64_t[]){7},1);assert(!follows);
    guide=0;assert(follow_tick()==0);guide=1; /* Nobody travels fast. */
    distance=4;assert(follow_tick()==0);distance=5;
    /* A short walk becomes a run, unless the companion cannot run. */
    pose=TIG_ART_ANIM_WALK;assert(follow_tick()==2);
    encumbrance=4;assert(follow_tick()==0);encumbrance=0;fatigue=0;assert(follow_tick()==0);fatigue=10;
    pose=TIG_ART_ANIM_RUN;assert(follow_tick()==0);pose=TIG_ART_ANIM_STAND;
    /* Those told to stay, detached or helpless are left alone. */
    npc_flags=ONF_AI_WAIT_HERE;assert(follow_tick()==0);npc_flags=0;
    detached=true;assert(follow_tick()==0);detached=false;
    active=false;assert(follow_tick()==0);active=true;
    paused=true;assert(follow_tick()==0);paused=false;dialog=true;assert(follow_tick()==0);dialog=false;
    /* A controlled companion leads: the hero follows too. */
    selected=2;assert(follow_tick()==3);
    puts("PASS: companions follow a fast guide at once, except the detached, waiting, helpless and exhausted");
}
"""
with tempfile.TemporaryDirectory(prefix="arcanum-catch-up-") as folder:
    exe = Path(folder) / "test"
    subprocess.run([*shlex.split(os.environ.get("CC", "cc")), "-std=c17", "-Wall", "-Wextra", "-Werror",
                    "-x", "c", "-", "-o", str(exe)], input=code, text=True, check=True)
    subprocess.run([str(exe)], check=True)
