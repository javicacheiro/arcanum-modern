#!/usr/bin/env python3
from pathlib import Path
import os
import shlex
import subprocess
import tempfile

root=Path(__file__).resolve().parents[1]
source=(root/'source/src/ui/modern_map_travel.inc').read_text()
code=r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>
#include <stdlib.h>
#include <string.h>
typedef uint64_t Uint64;
#define OBJ_HANDLE_NULL 0
enum {WMAP_ROUTE_TYPE_TOWN,OBJ_F_LOCATION,UI_MSG_TYPE_FEEDBACK};
typedef struct {int64_t loc;} WmapRouteWaypoint;
typedef struct {WmapRouteWaypoint waypoints[1000];int length;} WmapRoute;
typedef struct {int num;char* str;} MesFileEntry;
typedef struct {int type;char* str;} UiMessage;
static WmapRoute wmap_ui_routes[1];
static int wmap_ui_worldmap_mes_file;
static int feedback,closed,moves,previews,failed_preview;
static bool can_start=true,idle,valid=true,combat,camera_follow;
static int map_id=1;
static int64_t player=1,location;
static Uint64 ticks=100;
static Uint64 SDL_GetTicks(void){return ticks;}
static int64_t player_get_local_pc_obj(void){return 1;}
static int64_t combat_input_actor(void){return player;}
static bool turns;
static bool combat_turn_based_is_active(void){return turns;}
/* 7 and 8 are companions, 8 of 7; 5 is a stranger. */
enum {OBJ_F_TYPE=1,OBJ_F_NPC_FLAGS,OBJ_F_CURRENT_AID,OBJ_TYPE_NPC=9,ONF_AI_WAIT_HERE=1};
enum {TIG_ART_ANIM_STAND,TIG_ART_ANIM_WALK,TIG_ART_ANIM_RUN=6};
static int distance,npc_flags,pose,fatigue=10,follows;
static bool detached,active=true,paused,dialog;
static int64_t critter_pc_leader_get(int64_t obj){return obj>=7||obj==2?1:0;}
static int64_t critter_leader_get(int64_t obj){return obj==8?7:critter_pc_leader_get(obj);}
static int64_t modern_party_follow_target(int64_t obj,int64_t leader){return obj==player||detached?0:obj==1||leader==1?player:leader;}
static int object_dist(int64_t a,int64_t b){assert(a!=b);return distance;}
static bool critter_is_active(int64_t obj){(void)obj;return active;}
static int critter_fatigue_current(int64_t obj){(void)obj;return fatigue;}
static int obj_field_int32_get(int64_t obj,int field){return field==OBJ_F_TYPE?(obj==1?0:OBJ_TYPE_NPC):field==OBJ_F_NPC_FLAGS?npc_flags:pose;}
static int tig_art_id_anim_get(int art){return art;}
static bool anim_goal_follow_obj(int64_t obj,int64_t target){assert(target==(obj==8?7:player));follows++;return true;}
static bool sub_45B300(void){return paused;}
static int64_t anim_pace_guide(int64_t obj,int64_t followed);
static int modern_ui_running_speed(void);
static bool dialog_ui_is_local_pc_in_dialog(void){return dialog;}
static int starts,changes;
static void combat_log_control(int64_t from,int64_t to,const char* why){
    assert(to==player);
    if(!strcmp(why,"town_route_start")){assert(from==1);starts++;}
    else {assert(!strcmp(why,"town_route_control_changed") && from!=to);changes++;}
}
static int64_t obj_field_int64_get(int64_t obj,int field){assert(obj==player&&player);(void)field;assert(valid);return location;}
static void mes_get_msg(int f,MesFileEntry* e){(void)f;assert(e->num==610);e->str="feedback";}
static void intgame_message_window_display_msg(UiMessage* m){(void)m;feedback++;}
static bool anim_preview_route_segment(int64_t obj,int64_t from,int64_t to){
    assert(obj==player);(void)from;(void)to;return ++previews!=failed_preview;
}
enum {ENCUMBRANCE_LEVEL_SIGNIFICANT=4};
static int speed,encumbrance,native,walks,runs;
static bool network;
static bool tig_net_is_active(void){return network;}
static int modern_ui_travel_speed(void){return speed;}
static int critter_encumbrance_level_get(int64_t obj){(void)obj;return encumbrance;}
static bool begin_move(int64_t obj,int* kind){assert(obj==player);(*kind)++;moves++;camera_follow=false;return can_start;}
static bool anim_goal_move_to_tile(int64_t obj,int64_t loc){(void)loc;return begin_move(obj,&native);}
static bool anim_goal_walk_to_tile(int64_t obj,int64_t loc){(void)loc;return begin_move(obj,&walks);}
static bool anim_goal_run_to_tile(int64_t obj,int64_t loc){(void)loc;return begin_move(obj,&runs);}
static int map_current_map(void){return map_id;}
static void sub_436D20(int flags,int zero){assert(can_start && flags==0x80000 && zero==0);camera_follow=true;}
static void wmap_ui_close(void){closed++;}
static bool obj_handle_is_valid(int64_t obj){(void)obj;return valid;}
static int64_t fighter;
static bool combat_critter_is_combat_mode_active(int64_t obj){return combat || (fighter && obj==fighter);}
static bool sub_423300(int64_t obj,void* id){(void)obj;(void)id;return true;}
static bool anim_is_idle(int64_t obj){(void)obj;return idle;}
''' + source + r'''
static void reset(void){
    modern_map_route_cancel_tracking();
    wmap_ui_routes[0]=(WmapRoute){.length=3,.waypoints={{10},{20},{30}}};
    feedback=closed=moves=previews=failed_preview=0;
    can_start=valid=true;idle=combat=camera_follow=false;map_id=1;player=1;location=0;ticks=100;
}
/* Waits out the check interval, then counts who was told to follow. */
static int64_t running_guide;static int running_speed=1;
static int modern_ui_running_speed(void){return running_speed;}
static int64_t anim_pace_guide(int64_t obj,int64_t followed){
    int64_t guide=modern_map_travel_guide(obj,followed);return guide?guide:running_guide;
}
static int follow_tick(void){
    const int64_t members[]={7,8};
    ticks+=TOWN_FOLLOW_CHECK_MS;follows=0;modern_map_travel_follow_tick(members,2);return follows;
}
static void check_followers(void){
    speed=8;reset();distance=5;assert(follow_tick()==0); /* No journey. */
    wmap_ui_routes[0].length=1;modern_town_route_start();location=0;
    /* Idle companions set off at once, not at their next heartbeat. */
    assert(follow_tick()==2);follows=0;modern_map_travel_follow_tick((int64_t[]){7},1);assert(!follows);
    distance=4;assert(follow_tick()==0);distance=5;
    /* A short walk becomes a run, unless the companion cannot run. */
    pose=TIG_ART_ANIM_WALK;assert(follow_tick()==2);
    encumbrance=4;assert(follow_tick()==0);encumbrance=0;fatigue=0;assert(follow_tick()==0);fatigue=10;
    pose=TIG_ART_ANIM_RUN;assert(follow_tick()==0);pose=TIG_ART_ANIM_STAND;
    /* Those told to stay, detached, helpless or fighting are left alone. */
    npc_flags=ONF_AI_WAIT_HERE;assert(follow_tick()==0);npc_flags=0;
    detached=true;assert(follow_tick()==0);detached=false;
    active=false;assert(follow_tick()==0);active=true;
    fighter=7;assert(follow_tick()==1);fighter=0;
    paused=true;assert(follow_tick()==0);paused=false;dialog=true;assert(follow_tick()==0);dialog=false;
    speed=1;assert(follow_tick()==0);speed=8;assert(follow_tick()==2);
    /* Stragglers keep the journey's pace after the arrival; the traveller does not. */
    location=10;idle=true;modern_map_route_tick();assert(!town_travel_actor);
    assert(modern_map_travel_guide(7,1)==1 && modern_map_travel_boost(7,1)==4 && follow_tick()==2);
    assert(!modern_map_travel_guide(1,0) && modern_map_travel_boost(1,0)==1 && !modern_map_travel_guide(5,1));
    location=11;assert(!modern_map_travel_guide(7,1));location=10; /* He walks on. */
    player=2;assert(!modern_map_travel_guide(7,1));player=1;
    map_id=2;assert(!modern_map_travel_guide(7,1));map_id=1;assert(modern_map_travel_guide(7,1)==1);
    /* It ends when all have joined, after a while, or with the next order. */
    distance=4;assert(follow_tick()==0 && !modern_map_travel_guide(7,1));distance=5;
    reset();wmap_ui_routes[0].length=1;modern_town_route_start();location=10;idle=true;modern_map_route_tick();
    ticks+=TOWN_ARRIVAL_WAIT_MS-1;assert(modern_map_travel_guide(7,1)==1);ticks++;assert(!modern_map_travel_guide(7,1));
    ticks=100;modern_map_route_cancel_tracking();assert(!modern_map_travel_guide(7,1));
    /* A controlled companion leads: the hero follows too. */
    reset();player=2;wmap_ui_routes[0].length=1;modern_town_route_start();ticks=1000000;
    assert(follow_tick()==3 && modern_map_travel_guide(1,2)==2 && modern_map_travel_guide(8,7)==2);
    /* Fast running needs no journey. */
    reset();running_guide=1;ticks=2000000;assert(follow_tick()==0);
    running_speed=2;assert(follow_tick()==2);running_guide=0;assert(follow_tick()==0);running_speed=1;
    speed=distance=follows=starts=0;reset();
}
static void check_speed(void){
    /* Classic and multiplayer keep the native gait. */
    reset();speed=0;native=0;modern_town_route_start();assert(native==1 && modern_map_travel_boost(1,0)==1);
    reset();speed=8;network=true;native=0;modern_town_route_start();assert(native==1 && modern_map_travel_boost(1,0)==1);network=false;
    const int speeds[]={1,2,4,8},boosts[]={1,1,2,4};
    for(int i=0;i<4;i++){
        speed=speeds[i];
        reset();walks=runs=0;assert(modern_map_travel_boost(1,0)==1); /* No journey yet. */
        modern_town_route_start();assert(walks==(i==0) && runs==(i>0));
        assert(modern_map_travel_boost(1,0)==boosts[i]);
        assert(modern_map_travel_boost(7,1)==boosts[i]); /* A follower of the traveller. */
        /* So does a companion's own follower; strangers do not. */
        assert(modern_map_travel_boost(8,7)==boosts[i] && modern_map_travel_boost(7,0)==1);
        assert(modern_map_travel_boost(5,1)==1 && modern_map_travel_boost(5,0)==1);
        assert(modern_map_travel_guide(7,1)==(i>0) && modern_map_travel_guide(1,0)==(i>0) && !modern_map_travel_guide(5,1));
        /* Well behind: more steps with the distance, for followers only. */
        const int gaps[]={6,7,13,14,21,90},shares[]={1,2,2,3,4,4};
        for(int g=0;g<6;g++) {
            distance=gaps[g];assert(modern_map_travel_boost(7,1)==(i?shares[g]*boosts[i]:1));
            assert(modern_map_travel_boost(1,0)==boosts[i]);
        }
        distance=0;
        /* Later legs keep the pace. */
        location=10;idle=true;modern_map_route_tick();assert(moves==2 && walks==(i==0?2:0) && runs==(i>0?2:0));
        fighter=7;assert(modern_map_travel_boost(7,1)==1 && modern_map_travel_boost(1,0)==boosts[i]);
        fighter=1;assert(modern_map_travel_boost(7,1)==1 && modern_map_travel_boost(1,0)==1);fighter=0;
        turns=true;assert(modern_map_travel_boost(1,0)==1);turns=false;
        modern_map_route_cancel_tracking();assert(modern_map_travel_boost(1,0)==1);
    }
    /* An overloaded character still cannot run. */
    speed=4;encumbrance=4;reset();walks=runs=0;modern_town_route_start();assert(walks==1 && !runs);
    speed=encumbrance=starts=0;reset();
}
int main(void){
    check_speed();
    check_followers();
    reset();player=0;modern_town_route_start();assert(!moves && !previews && feedback && !starts);
    reset();turns=true;modern_town_route_start();assert(!moves && !previews && feedback && !starts);turns=false;
    reset();player=2;modern_town_route_start();assert(town_travel_actor==2 && starts==1);
    idle=true;location=10;modern_map_route_tick();assert(moves==2 && town_travel_actor==2);
    player=1;location=20;modern_map_route_tick();assert(moves==2 && !town_travel_actor && changes==1);
    reset();failed_preview=2;assert(modern_town_route_start());assert(feedback==1 && !moves && !closed);
    reset();can_start=false;modern_town_route_start();assert(feedback==1 && moves==1 && !closed);
    reset();modern_town_route_start();assert(previews==3 && moves==1 && closed==1 && !feedback);
    modern_map_route_tick();assert(town_travel_actor);
    /* Every point is visited in order, including beyond both former limits. */
    reset();player=2;wmap_ui_routes[0].length=1000;
    for(int i=0;i<1000;i++)wmap_ui_routes[0].waypoints[i].loc=(i%2)?20:10;
    modern_town_route_start();assert(previews==1000);
    wmap_ui_routes[0].length=0; /* Reopening/clearing the map cannot truncate travel. */
    for(int i=0;i<1000;i++) {
        assert(town_travel_destination==((i%2)?20:10));
        assert(camera_follow); /* Each new animation must retain camera tracking. */
        location=town_travel_destination;idle=false;modern_map_route_tick();
        assert(moves==i+1); /* Tile reached but animation still in progress. */
        idle=true;modern_map_route_tick();
    }
    assert(moves==1000 && !town_travel_actor && !town_travel_points && !feedback);
    reset();modern_town_route_start();location=10;idle=true;can_start=false;
    modern_map_route_tick();assert(!town_travel_actor && !town_travel_points && feedback==1);
    reset();modern_town_route_start();location=10;idle=true;failed_preview=4;
    modern_map_route_tick();assert(!town_travel_actor && moves==1 && feedback==1);
    reset();modern_town_route_start();idle=true;modern_map_route_tick();ticks+=749;
    modern_map_route_tick();assert(!feedback);ticks++;modern_map_route_tick();assert(feedback==1);
    modern_map_route_tick();assert(feedback==1);
    reset();modern_town_route_start();idle=true;modern_map_route_tick();idle=false;ticks+=1000;
    modern_map_route_tick();assert(!feedback && !town_travel_idle_since);
    reset();modern_town_route_start();valid=false;modern_map_route_tick();assert(!town_travel_actor && !feedback);
    reset();modern_town_route_start();player=2;modern_map_route_tick();assert(!town_travel_actor && !feedback);
    /* A conversation ends the journey without blaming the path, even after a while. */
    reset();modern_town_route_start();idle=true;modern_map_route_tick();dialog=true;ticks+=10000;
    modern_map_route_tick();assert(!town_travel_actor && !town_travel_points && !feedback);
    dialog=false;modern_map_route_tick();assert(!feedback);
    reset();modern_town_route_start();map_id=2;modern_map_route_tick();assert(!town_travel_actor && !feedback);
    reset();modern_town_route_start();combat=true;modern_map_route_tick();assert(!town_travel_actor && !feedback);
    reset();modern_town_route_start();modern_map_route_cancel_tracking();idle=true;ticks+=10000;
    modern_map_route_tick();assert(!town_travel_actor && !feedback);
}
'''
with tempfile.TemporaryDirectory(prefix='arcanum-map-travel-') as directory:
    path=Path(directory);(path/'test.c').write_text(code)
    subprocess.run([*shlex.split(os.environ.get('CC','cc')),'-std=c17','-Wall','-Wextra','-Werror',str(path/'test.c'),'-o',str(path/'test')],check=True)
    subprocess.run([str(path/'test')],check=True)
print('PASS: route preflight, 1000 streamed waypoints, animation completion, travel speeds, followers, movement rejection, blocked feedback and interruption tracking')
