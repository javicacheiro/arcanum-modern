#!/usr/bin/env python3
"""Exercise automatic local-map waypoints and atomic failure using production C."""
from pathlib import Path
import os
import shlex
import subprocess
import tempfile

root=Path(__file__).resolve().parents[1]
source=(root/'source/src/ui/modern_map_route.inc').read_text()
source=source[source.index('enum {TOWN_ROUTE_SPAN='):]
code=r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <string.h>
#include <stdlib.h>
#include <limits.h>
typedef uint64_t Uint64;
#define PATH_ROUTE_MAX_STEPS 200
#define PATH_JOURNEY_MAX_STEPS 1200
#define LOCATION_GET_X(loc) ((uint32_t)(loc))
#define LOCATION_GET_Y(loc) ((uint32_t)((uint64_t)(loc)>>32))
static int64_t location_make(int64_t x,int64_t y){return (int64_t)(((uint64_t)y<<32)|(uint32_t)x);}
typedef struct {int x,y;} WmapCoords;
typedef struct {int automatic,field_4;WmapCoords coords;int64_t loc;int start,steps;} WmapRouteWaypoint;
typedef struct {WmapRouteWaypoint initial_waypoints[30];WmapRouteWaypoint* waypoints;int capacity,length,field_3C4;} WmapRoute;
typedef struct {int num;char* str;} MesFileEntry;
typedef struct {int type;char* str;} UiMessage;
enum {WMAP_ROUTE_TYPE_TOWN,OBJ_F_LOCATION,UI_MSG_TYPE_FEEDBACK};
static WmapRoute wmap_ui_routes[1];
static int wmap_ui_tmi,wmap_ui_worldmap_mes_file,wmap_ui_mode,dword_5C9AD8;
static int calls,blocked,feedback,refreshes;
static bool place;
static bool modern_town_place_at(const WmapCoords* coords){(void)coords;return place;}
static Uint64 ticks,probe_time;
static int64_t player_loc;
static Uint64 SDL_GetTicks(void){return ticks;}
static int64_t actor=1;
static int64_t combat_input_actor(void){return actor;}
static bool combat_turn_based_is_active(void){return false;}
static int64_t obj_field_int64_get(int64_t obj,int field){assert(obj==actor&&actor);(void)field;return player_loc;}
static void townmap_coords_to_loc(void* tmi,int x,int y,int64_t* loc){(void)tmi;*loc=location_make(x,y);}
static void townmap_loc_to_coords(void* tmi,int64_t loc,int* x,int* y){(void)tmi;*x=LOCATION_GET_X(loc);*y=LOCATION_GET_Y(loc);}
static void mes_get_msg(int f,MesFileEntry* e){(void)f;feedback=e->num;e->str="feedback";}
static void intgame_message_window_display_msg(UiMessage* m){(void)m;}
static void sub_5648E0(int i,int kind,bool flag){(void)i;(void)kind;(void)flag;}
static void sub_5649C0(void){}
static void refresh(void){refreshes++;}
static struct {void (*refresh)(void);} wmap_ui_mode_info[]={{refresh}};
static bool anim_preview_route_segment(int64_t obj,int64_t from,int64_t to){
    assert(obj==actor);calls++;ticks+=probe_time;
    int dx=(int)LOCATION_GET_X(to)-(int)LOCATION_GET_X(from);
    int dy=(int)LOCATION_GET_Y(to)-(int)LOCATION_GET_Y(from);
    assert(dx>=-200 && dx<=200 && dy>=-200 && dy<=200);
    if(blocked==3 && (dx>128 || dx<-128 || dy>128 || dy<-128))return false;
    if(blocked==1)return false;
    /* A long wall at x=100 with its only gap far below. */
    if(blocked==7)return (LOCATION_GET_X(from)<100)==(LOCATION_GET_X(to)<100) || LOCATION_GET_Y(from)>=400;
    if(blocked==4)return LOCATION_GET_X(to)<100;
    if(blocked==5)return LOCATION_GET_X(to)!=100 || LOCATION_GET_Y(to)!=10;
    if(blocked==6)return LOCATION_GET_X(to)>100 || (LOCATION_GET_X(from)>100);
    if(blocked==2 && LOCATION_GET_X(to)==210 && LOCATION_GET_Y(to)==10)return false;
    return true;
}
static bool location_in_dir(int64_t loc,int rot,int64_t* next){
    static const int dx[]={0,1,1,1,0,-1,-1,-1},dy[]={-1,-1,0,1,1,1,0,-1};
    *next=location_make((int64_t)LOCATION_GET_X(loc)+dx[rot],(int64_t)LOCATION_GET_Y(loc)+dy[rot]);return true;
}
static int64_t closed=-1;
static bool tile_is_blocking(int64_t loc,bool loose){(void)loose;return loc==closed;}
/* The way round: down, along and up again. */
static int journeys,journey_down,journey_goals;
static int anim_preview_journey(int64_t obj,int64_t from,const int64_t* goals,int count,int8_t* rotations,int capacity,int budget,int64_t* to){
    assert(obj==actor && count>0 && count<=25 && capacity==PATH_JOURNEY_MAX_STEPS && budget<=2000);
    journeys++;journey_goals=count;
    for(int i=0;i<count;i++)assert(goals[i]!=from && goals[i]!=closed);
    if(!journey_down)return 0;
    int64_t goal=goals[count/2];int n=0;
    int across=(int)LOCATION_GET_X(goal)-(int)LOCATION_GET_X(from);
    assert(LOCATION_GET_Y(goal)==LOCATION_GET_Y(from) && across>0);
    for(int i=0;i<journey_down;i++)rotations[n++]=4;
    for(int i=0;i<across;i++)rotations[n++]=2;
    for(int i=0;i<journey_down;i++)rotations[n++]=0;
    *to=goal;return n;
}
/* Straight on, then down: one turn. */
enum {WMAP_UI_MODE_TOWN=0};
static bool wmap_ui_created=true;
static int searches;
static int anim_preview_route_steps(int64_t obj,int64_t from,int64_t to,int8_t* rotations,int capacity){
    assert(obj==actor);searches++;
    int across=(int)LOCATION_GET_X(to)-(int)LOCATION_GET_X(from),down=(int)LOCATION_GET_Y(to)-(int)LOCATION_GET_Y(from),n=0;
    assert(across>=0 && down>=0 && across+down<=capacity);
    while(across--)rotations[n++]=2;
    while(down--)rotations[n++]=4;
    return n;
}
''' + source + r'''
static void reset(void){
    if(wmap_ui_routes[0].waypoints!=wmap_ui_routes[0].initial_waypoints)free(wmap_ui_routes[0].waypoints);
    memset(wmap_ui_routes,0,sizeof(wmap_ui_routes));
    wmap_ui_routes[0].waypoints=wmap_ui_routes[0].initial_waypoints;wmap_ui_routes[0].capacity=30;
    calls=blocked=feedback=refreshes=journeys=journey_down=journey_goals=0;closed=-1;place=false;ticks=probe_time=0;player_loc=location_make(10,10);
}
static void check_route(int x,int y,int expected){
    WmapCoords target={x,y};assert(modern_town_route_add(&target));
    WmapRoute* r=&wmap_ui_routes[0];assert(r->length==expected);
    int64_t previous=player_loc;
    for(int i=0;i<r->length;i++){
        assert(town_route_distance(previous,r->waypoints[i].loc)<=200);
        assert(previous!=r->waypoints[i].loc);previous=r->waypoints[i].loc;
    }
    assert(previous==location_make(x,y));assert(dword_5C9AD8==expected-1);
}
int main(void){
    reset();actor=0;WmapCoords point={30,10};assert(!modern_town_route_add(&point)&&!calls);
    actor=2;player_loc=location_make(430,10);check_route(30,10,2);
    actor=1;reset();check_route(30,10,1);
    reset();check_route(100,10,1);check_route(150,10,2);
    check_route(202,10,3);
    WmapRoute before;
    reset();
    for(int i=1;i<=1000;i++)check_route(10+i,10,i);
    assert(wmap_ui_routes[0].capacity>=1000);
    check_route(2020,10,1006);
    for(int i=999;i<1006;i++)assert(wmap_ui_routes[0].waypoints[i].automatic==(i>=1000 && i<1005));
    reset();check_route(202,10,1);
    reset();check_route(100,100,1);
    reset();player_loc=location_make(100,100);check_route(10,10,1);
    reset();blocked=2;check_route(500,10,3);
    reset();blocked=3;check_route(410,10,4);
    reset();check_route(20,10,1);blocked=1;before=wmap_ui_routes[0];
    WmapCoords target={100,10};assert(!modern_town_route_add(&target));
    assert(!memcmp(&before,&wmap_ui_routes[0],sizeof(before)));assert(feedback==610);
    assert(calls<=TOWN_ROUTE_PROBES+1);
    reset();probe_time=250;target=(WmapCoords){100,10};assert(!modern_town_route_add(&target));
    assert(calls==1 && !wmap_ui_routes[0].length);
    reset();target=(WmapCoords){10,10};assert(!modern_town_route_add(&target));assert(!calls);
    /* Only a recorded place may be reached from the tile beside it. */
    reset();blocked=5;target=(WmapCoords){100,10};
    assert(!modern_town_route_add(&target) && feedback==610);
    feedback=0;place=true;assert(modern_town_route_add(&target) && !feedback);
    WmapRouteWaypoint* last=&wmap_ui_routes[0].waypoints[wmap_ui_routes[0].length-1];
    assert(town_route_distance(last->loc,location_make(100,10))==1 && LOCATION_GET_X(last->loc)<100);
    assert(last->coords.x==100 && last->coords.y==10); /* still shown at the place */
    reset();place=true;blocked=6;target=(WmapCoords){100,10};assert(modern_town_route_add(&target));
    last=&wmap_ui_routes[0].waypoints[0];assert(LOCATION_GET_X(last->loc)==101); /* only the far side is open */
    reset();place=true;blocked=1;assert(!modern_town_route_add(&target) && !wmap_ui_routes[0].length && feedback==610);
    reset();place=true;blocked=1;probe_time=100;assert(!modern_town_route_add(&target));
    assert(ticks<=600 && !wmap_ui_routes[0].length); /* bounded even when it is unreachable */
    reset();place=true;target=(WmapCoords){0,0};blocked=4;player_loc=location_make(1,0);
    assert(modern_town_route_add(&target));
    reset();check_route(1000,1000,5);
    /* A way round that first leads away: found whole, then cut into legs. */
    reset();blocked=7;target=(WmapCoords){200,10};assert(!modern_town_route_add(&target) && journeys==1);
    reset();blocked=7;journey_down=400;assert(modern_town_route_add(&target) && journeys==1 && journey_goals==25 && !feedback);
    WmapRoute* route=&wmap_ui_routes[0];int64_t at=player_loc;
    assert(route->length>=7);
    for(int i=0;i<route->length;i++){
        assert(town_route_distance(at,route->waypoints[i].loc)<=200);
        assert(anim_preview_route_segment(actor,at,route->waypoints[i].loc));
        assert(route->waypoints[i].automatic==(i<route->length-1));at=route->waypoints[i].loc;
    }
    assert(at==location_make(200,10));
    /* Somebody stands on the exact tile: one beside it will do. */
    reset();blocked=7;journey_down=400;closed=location_make(200,10);
    assert(modern_town_route_add(&target) && journey_goals==24);
    /* The drawn way turns where the walk does, and is searched once. */
    reset();int x,y;assert(!modern_map_local_turn(0,&x,&y) && !searches);
    check_route(60,40,1);
    assert(modern_map_local_turn(0,&x,&y) && x==10 && y==10 && modern_map_local_turn(1,&x,&y) && x==60 && y==10);
    assert(modern_map_local_turn(2,&x,&y) && x==60 && y==40 && !modern_map_local_turn(3,&x,&y) && !modern_map_local_turn(-1,&x,&y));
    for(int i=0;i<9;i++)modern_map_local_turn(0,&x,&y);
    assert(searches==1);
    check_route(90,40,2);assert(modern_map_local_turn(0,&x,&y) && searches==2 && modern_map_local_turn(3,&x,&y) && x==90 && y==40);
    /* Removing a point keeps the rest; another one replaces it. */
    route->length=1;assert(modern_map_local_turn(0,&x,&y) && searches==2 && !modern_map_local_turn(3,&x,&y));
    check_route(60,90,2);assert(modern_map_local_turn(0,&x,&y) && searches==3 && modern_map_local_turn(3,&x,&y) && y==90);
    /* Walking with the map open searches again now and then, not in every frame. */
    player_loc=location_make(12,10);ticks=100;assert(modern_map_local_turn(0,&x,&y) && x==10 && searches==3);
    ticks=600;assert(modern_map_local_turn(0,&x,&y) && x==12 && searches==5);
    route->length=0;assert(!modern_map_local_turn(0,&x,&y));
    wmap_ui_created=false;assert(!modern_map_local_turn(0,&x,&y));
    free(town_line.turns);free(town_line.legs);
    reset();
}
'''
with tempfile.TemporaryDirectory(prefix='arcanum-map-route-') as directory:
    path=Path(directory);(path/'test.c').write_text(code)
    subprocess.run([*shlex.split(os.environ.get('CC','cc')),'-std=c17','-Wall','-Wextra','-Werror',str(path/'test.c'),'-o',str(path/'test')],check=True)
    subprocess.run([str(path/'test')],check=True)
print('PASS: distant waypoints, diagonals, detours, places on blocked tiles, long ways round, the drawn way, 1000-point growth, appending, timeout and atomic failure')
