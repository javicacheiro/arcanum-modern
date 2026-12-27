#!/usr/bin/env python3
"""Drive the production animation scheduler and measure fast travel and running."""
from pathlib import Path
import os
import shlex
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1] / "source/src/game"
anim = (root / "anim.c").read_text()
time = (root / "timeevent.c").read_text()


def function(text, signature):
    start = text.index(signature + "\n{")
    return text[start:text.index("\n}", start) + 3]


limit = anim[anim.index("enum { ANIM_TRAVEL_MAX_STEPS"):]
limit = limit[:limit.index("\n") + 1]
code = r"""
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define ASSERT assert
#define OBJ_HANDLE_NULL 0
#define tig_debug_printf(...) ((void)0)
typedef union { struct { unsigned int days, milliseconds; }; uint64_t value; } DateTime;
typedef struct { DateTime datetime; int type; struct { int integer_value; } params[4]; } TimeEvent;
enum { AGDATA_TARGET_OBJ, AGDATA_FLAGS_DATA, AGDATA_COUNT, AG_MOVE_TO_TILE=0, AG_FOLLOW, AG_ATTACK, AG_KILL,
 AG_MOVE_NEAR_OBJ, AG_RUN_NEAR_OBJ, ANIM_GOAL_MAX, STAT_SPEED=0, OBJ_F_CURRENT_AID=9,
 TIMEEVENT_TYPE_ANIM=0, PRIORITY_HIGHEST=6, OBJ_F_FLAGS=0, OBJ_F_TYPE, OF_DESTROYED=1, ANIM_ID_STR_SIZE=36 };
typedef struct { int slot_num, unique_id; } AnimID;
typedef struct { int type; union { int64_t obj; int data; } params[AGDATA_COUNT]; } AnimGoalData;
typedef struct AnimRunInfo {
 AnimID id; unsigned int flags; int current_goal, current_state, path_attached_to_stack_index;
 int64_t anim_obj; AnimGoalData goals[8], *cur_stack_data; DateTime pause_time, next_ping_time;
 struct { unsigned int flags; } path;
} AnimRunInfo;
typedef struct { bool (*func)(AnimRunInfo*); unsigned int field_10, field_18; int field_14, field_1C; } AnimGoalSubNode;
typedef struct { AnimGoalSubNode subnodes[15]; } AnimGoalNode;
static AnimRunInfo anim_run_info[216];
static int dword_5E34F4, dword_5A5978, dword_5DE6CC, anim_catch_up;
static const char* off_5A164C[ANIM_GOAL_MAX];
static bool stop_after, pause_after, turns, route, teleporting, paused_world;
static int moves, checks, stop_at, boost, interrupts, fight_at, teleport_at, dialog_at;
static bool sub_4305D0(AnimRunInfo* run) {
 moves++;
 if(moves==fight_at)boost=1;
 if(moves==teleport_at)teleporting=true;
 if(moves==dialog_at)paused_world=true;
 if(stop_at && moves==stop_at){
  if(stop_after)run->flags&=~1u;
  else if(pause_after)run->flags|=0x10000;
  else return false;
 }
 return true;
}
static bool ready(AnimRunInfo* run) { (void)run; checks++; return true; }
static bool moving(AnimRunInfo* run) { (void)run; return true; }
/* State 1 stands for the interruption checks that precede every step. */
static AnimGoalNode node={{ {ready,0x90000000,2,0,0}, {moving,0x90000000,3,0,0},
 {sub_4305D0,0x90000000,0x10000000,-2,-2} }};
static AnimGoalNode* anim_goal_nodes[ANIM_GOAL_MAX]={&node,&node,&node,&node,&node,&node};
static int64_t modern_map_travel_actor(void) { return route ? 1 : 0; }
static int modern_map_travel_boost(int64_t obj,int64_t followed) { return route && (obj==1 || followed==1) ? boost : 1; }
static int anim_running_boost(int64_t obj,int64_t followed) { assert(!route); return obj==1 || followed==1 ? boost : 1; }
static bool teleport_is_pending(void) { return teleporting; }
static bool sub_45B300(void) { return paused_world; }
static int64_t combat_input_actor(void) { return 1; }
/* Who leads, if this is a fast journey, and the Speed of each critter. */
static int64_t leader; static int speed_of[8];
static int64_t modern_map_travel_guide(int64_t obj,int64_t followed) { return leader && (obj==1 || followed==1) ? leader : 0; }
static int stat_level_get(int64_t obj,int stat) { assert(stat==STAT_SPEED); return speed_of[obj]; }
/* Frames per second of a run, as the engine computes them. */
static int sub_437990(int64_t obj,int art,int speed) { (void)obj;(void)art; return speed<8 ? 8+speed*12/8 : speed<30 ? 20+speed*10/30 : 30; }
static void anim_goal_interrupt_all_goals_of_priority(int p) { (void)p; }
static void anim_id_to_str(AnimID* id,char* str) { (void)id; *str=0; }
static bool anim_recover_handles(AnimRunInfo* run,AnimGoalSubNode* sub) { (void)run;(void)sub; return true; }
static int obj_field_int32_get(int64_t obj,int field) { (void)obj;(void)field; return 0; }
static void sub_423530(AnimRunInfo* run) { (void)run; }
static void sub_423540(AnimRunInfo* run) { (void)run; }
static void sub_423550(AnimRunInfo* run,bool rc) { (void)run;(void)rc; }
static void sub_423D10(AnimRunInfo* run,unsigned int* a,AnimGoalNode** b,AnimGoalData** c,bool* d) { (void)run;(void)a;(void)b;(void)c;(void)d; assert(0); }
static void sub_44C840(AnimRunInfo* run,AnimGoalNode* n) { (void)run;(void)n; }
static void anim_validate_active_goals(const char* s) { (void)s; }
static void combat_turn_based_end_critter_turn(int64_t obj) { (void)obj; }
static bool anim_interrupt(AnimID* id,int priority) { (void)priority; interrupts++; anim_run_info[id->slot_num].flags=0; return true; }
static bool combat_turn_based_is_active(void) { return turns; }
static bool combat_player_controls(int64_t obj) { (void)obj; return true; }
static bool equipped_throw_goal(AnimRunInfo* run) { (void)run; return false; }
static int64_t combat_critter_weapon(int64_t obj) { (void)obj; return 0; }
static bool modern_weapon_usable(int64_t a,int64_t b) { (void)a;(void)b; return true; }
static void combat_consume_action_points(int64_t obj,int n) { (void)obj;(void)n; }
static int combat_required_action_points_get(void) { return 0; }
static int combat_action_points_get(void) { return 0; }
static void sub_4B4320(int64_t obj) { (void)obj; }
static void sub_4B7010(int64_t obj) { (void)obj; }
static bool obj_type_is_critter(int type) { (void)type; return true; }
static bool tig_net_is_active(void) { return false; }
static bool tig_net_is_host(void) { return false; }
static int random_between(int a,int b) { (void)b; return a; }
static DateTime clock_now;
static TimeEvent queued; static bool pending;
static DateTime timeevent_anim_time_get(void) { return clock_now; }
/* New events join the queue after the tick, as in timeevent_ping. */
static bool timeevent_add_base(TimeEvent* event,DateTime* base) { assert(!pending); queued=*event;queued.datetime=*base;return pending=true; }
""" + "".join(function(time, s) for s in (
    "void sub_45A950(DateTime* datetime, unsigned int milliseconds)",
    "int datetime_compare(const DateTime* datetime1, const DateTime* datetime2)",
    "void datetime_add_milliseconds(DateTime* datetime, unsigned int milliseconds)",
)) + r"""
static bool timeevent_add_delay_base_at(TimeEvent* event,DateTime* delay,DateTime* base,DateTime* at) {
 DateTime due=base?*base:clock_now; datetime_add_milliseconds(&due,delay->milliseconds); *at=due; return timeevent_add_base(event,&due);
}
static bool timeevent_add_delay_at(TimeEvent* event,DateTime* delay,DateTime* at) { return timeevent_add_delay_base_at(event,delay,NULL,at); }
""" + limit + "".join(function(anim, s) for s in (
    "static unsigned int anim_speed_pause(int64_t obj, int speed)",
    "static int64_t anim_followed(AnimRunInfo* run_info)",
    "static int anim_travel_boost(AnimRunInfo* run_info)",
    "int64_t anim_pace_guide(int64_t obj, int64_t followed)",
    "static unsigned int anim_travel_pause(AnimRunInfo* run_info)",
    "static bool anim_schedule_at(AnimRunInfo* run_info, DateTime* due)",
    "bool sub_423C80(AnimRunInfo* run_info, DateTime* a2, int delay)",
    "bool anim_timeevent_process(TimeEvent* timeevent)",
)) + r"""
static void begin(int multiplier,int pause,int goal,int64_t obj,int64_t followed) {
 boost=multiplier;moves=checks=interrupts=stop_at=0;fight_at=teleport_at=dialog_at=0;stop_after=pause_after=turns=teleporting=paused_world=false;
 AnimRunInfo* run=&anim_run_info[0];
 *run=(AnimRunInfo){.flags=1,.anim_obj=obj};
 run->goals[0].type=goal;run->goals[0].params[AGDATA_TARGET_OBJ].obj=followed;
 run->pause_time.milliseconds=pause;
 /* Cross midnight during the run. */
 clock_now=(DateTime){.days=3,.milliseconds=86400000-4000};
 queued=(TimeEvent){.datetime=clock_now};pending=true;
}
static void tick(int ms) {
 datetime_add_milliseconds(&clock_now,8*ms);
 if(pending && datetime_compare(&clock_now,&queued.datetime)>=0){TimeEvent event=queued;pending=false;assert(anim_timeevent_process(&event));assert(dword_5A5978==-1);}
}
static void begin_run(int multiplier,int goal,int64_t obj,int64_t followed) {
 begin(multiplier,anim_speed_pause(obj,speed_of[obj]),goal,obj,followed);
 anim_run_info[0].goals[0].params[AGDATA_FLAGS_DATA].data=followed?0x1000:0;
}
static int run_for(int total,int frame) { for(int t=0;t<total;t+=frame)tick(frame); return moves; }
static void check_pace(void) {
 const int goals[]={AG_FOLLOW,AG_MOVE_NEAR_OBJ,AG_RUN_NEAR_OBJ};
 speed_of[1]=27;route=true;
 for(int b=1;b<=8;b*=2) {
  leader=1;begin_run(b,AG_MOVE_TO_TILE,1,0);int pace=run_for(10000,16);
  for(int g=0;g<3;g++) {
   /* A slow companion takes the leader's pace, at any multiple of it. */
   leader=1;speed_of[7]=3;begin_run(b,goals[g],7,1);int slow=run_for(10000,16);
   if(slow!=pace){printf("boost %d: slow follower %d steps, leader %d\n",b,slow,pace);exit(1);}
   /* Without a journey, or for a stranger, Speed counts as before. */
   leader=0;begin_run(1,goals[g],7,1);int own=run_for(10000,16);assert(own<pace*3/4);
   leader=1;begin_run(1,goals[g],7,5);assert(run_for(10000,16)==own);
   /* A faster one keeps its own pace. */
   leader=0;speed_of[7]=30;begin_run(b,goals[g],7,1);own=run_for(10000,16);
   leader=1;begin_run(b,goals[g],7,1);assert(run_for(10000,16)==own && own>=pace);
  }
 }
 leader=0;route=false;
 /* Fast running: the same pace; at normal speed everyone keeps their own. */
 for(int b=1;b<=8;b*=2) {
  speed_of[1]=30;begin_run(b,AG_MOVE_TO_TILE,1,0);int fast=run_for(10000,16);
  speed_of[1]=27;begin_run(b,AG_MOVE_TO_TILE,1,0);int pace=run_for(10000,16);
  for(int g=0;g<3;g++) {
   speed_of[7]=3;begin_run(b,goals[g],7,1);int slow=run_for(10000,16);
   if(b>1?slow!=pace:slow>=pace*3/4){printf("running %d: slow follower %d steps, leader %d\n",b,slow,pace);exit(1);}
   speed_of[7]=30;begin_run(b,goals[g],7,1);assert(run_for(10000,16)==fast);
  }
 }
 memset(speed_of,0,sizeof(speed_of));
}
int main(void) {
 check_pace();
 const int frames[]={5,7,16,33,50},pauses[]={30,33,50,58};
 /* Map routes multiply the pace by up to 4, running by up to 8. */
 for(int r=0;r<2;r++)for(int p=0;p<4;p++)for(int f=0;f<5;f++)for(int b=2;b<=8;b*=2) {
  route=r!=0;
  int expected=10000*b/pauses[p];
  begin(b,pauses[p],AG_MOVE_TO_TILE,1,0);int got=run_for(10000,frames[f]);
  /* The full multiple of the nominal pace, at any frame rate. */
  if(!(got>=expected*98/100 && got<=expected*102/100+2)){printf("pause %d frame %d boost %d: %d, expected %d\n",pauses[p],frames[f],b,got,expected);return 1;}
  assert(checks==got); /* Every extra step repeats the usual checks. */
  begin(b,pauses[p],AG_FOLLOW,7,1);assert(run_for(10000,frames[f])==got); /* Followers keep pace. */
  /* Following turns into a flagged approach once under way. */
  for(int goal=AG_MOVE_NEAR_OBJ;goal<=AG_RUN_NEAR_OBJ;goal++) {
   begin(b,pauses[p],goal,7,1);anim_run_info[0].goals[0].params[AGDATA_FLAGS_DATA].data=0x1000;
   assert(run_for(10000,frames[f])==got);
  }
  begin(1,pauses[p],AG_MOVE_TO_TILE,1,0);int normal=run_for(10000,frames[f]);
  assert(normal<=10000/pauses[p]+1);
  /* Bystanders, and goals that merely target the traveller, are not boosted. */
  begin(b,pauses[p],AG_MOVE_TO_TILE,7,0);assert(run_for(10000,frames[f])==normal);
  begin(b,pauses[p],AG_MOVE_TO_TILE,7,1);assert(run_for(10000,frames[f])==normal);
  begin(b,pauses[p],AG_FOLLOW,7,5);assert(run_for(10000,frames[f])==normal);
  begin(b,pauses[p],AG_RUN_NEAR_OBJ,7,1);assert(run_for(10000,frames[f])==normal);
 }
 /* A stall runs a bounded number of steps and leaves no backlog. */
 begin(4,30,AG_MOVE_TO_TILE,1,0);tick(250);assert(moves==ANIM_TRAVEL_MAX_STEPS);
 int before=moves;tick(5);assert(moves<=before+1);
 /* A fight, a map change or a paused world leaves the rest of the batch to
  * the normal pace, on that very step. */
 int* const breaks[]={&fight_at,&teleport_at,&dialog_at};
 route=false;
 for(int i=0;i<3;i++) {
  begin(8,30,AG_MOVE_TO_TILE,1,0);*breaks[i]=3;tick(60);assert(moves==3 && pending);
  tick(16);assert(moves==3);tick(16);assert(moves==4);
  begin(8,30,AG_MOVE_TO_TILE,1,0);*breaks[i]=3;run_for(3000,16);assert(moves<=3+3000/30);
 }
 /* Arrival, removal and suspension end the batch on that very step. */
 begin(4,30,AG_MOVE_TO_TILE,1,0);stop_at=5;tick(250);assert(moves==5 && interrupts==1 && !pending);
 begin(4,30,AG_MOVE_TO_TILE,1,0);stop_at=5;stop_after=true;tick(250);assert(moves==5 && !pending);
 begin(4,30,AG_MOVE_TO_TILE,1,0);stop_at=5;pause_after=true;tick(250);assert(moves==5 && pending);
 for(int i=0;i<20;i++)tick(16);
 assert(moves==5);
 puts("PASS: 2x to 8x step rates at 20 to 200 fps, followers at their leader's pace, bystanders, stalls, fights, map changes, arrival and interruption");
}
"""
with tempfile.TemporaryDirectory(prefix="arcanum-travel-speed-") as folder:
    exe = Path(folder) / "test"
    subprocess.run([*shlex.split(os.environ.get("CC", "cc")), "-std=c17", "-Wall", "-Wextra", "-Werror",
                    "-Wno-sign-compare", "-Wno-unused-variable", "-x", "c", "-", "-o", str(exe)], input=code, text=True, check=True)
    subprocess.run([str(exe)], check=True)
