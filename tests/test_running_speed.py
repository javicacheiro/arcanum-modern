#!/usr/bin/env python3
"""Check who runs faster, when, and how the setting is chosen and stored."""
from pathlib import Path
import os
import re
import shlex
import subprocess
import tempfile

src = Path(__file__).resolve().parents[1] / "source/src"
anim = (src / "game/anim.c").read_text()
ui = (src / "ui/modern_ui.c").read_text()


def function(text, signature):
    start = text.index(signature + "\n{")
    return text[start:text.index("\n}", start) + 3]


distance = re.search(r"enum \{ ANIM_FOLLOW_SPRINT_DISTANCE[^\n]*\n", anim).group()
menu = function(ui, "static void draw_menu(void)")
row = menu[menu.index("            if(options_tab==0 && i==6) {"):]
row = row[:row.index("\n            }\n") + 15]
action = ui[ui.index("    case RUNNING_SPEED_LESS_ACTION:\n    case RUNNING_SPEED_MORE_ACTION:"):]
action = action[:action.index("        break;\n") + 15]
actions = re.search(r"^enum \{\n    OPTIONS_GAME_HELP_FOOTER[^}]*\};\n", ui, re.M).group()
save = re.search(r'^ +fprintf\(f,"MapTravelSpeed=[^\n]*\n', ui, re.M).group()
load = re.search(r'sscanf\(line,"RunningSpeed=[^\n]*running_speed=value;', ui).group()
getter = re.search(r"^int modern_ui_running_speed\(void\)[^\n]*\n", ui, re.M).group()

code = r"""
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define OBJ_HANDLE_NULL 0
#define TIG_ART_ANIM_RUN 3
#define SDL_clamp(x,a,b) ((x)<(a)?(a):(x)>(b)?(b):(x))
#define tr(fr,en) en
enum { OBJ_F_CURRENT_AID, STAND=0, WALK=1, STEALTH=2, RUN=TIG_ART_ANIM_RUN };
enum { PC=1, FOLLOWER, NESTED, DETACHED, STRANGER, STRANGERS_MATE, OBJECTS };
static bool enabled=true,network,turns;
static int pose[OBJECTS],place[OBJECTS];
static bool fighting[OBJECTS],concealed[OBJECTS],apart[OBJECTS];
static int64_t selected;
static int64_t player_get_local_pc_obj(void) { return PC; }
static bool tig_net_is_active(void) { return network; }
static bool combat_turn_based_is_active(void) { return turns; }
static bool combat_critter_is_combat_mode_active(int64_t obj) { return fighting[obj]; }
static int obj_field_int32_get(int64_t obj,int field) { (void)field; return pose[obj]; }
static int tig_art_id_anim_get(int art) { return art; }
static bool critter_is_concealed(int64_t obj) { return concealed[obj]; }
static int64_t combat_input_actor(void) { return selected ? selected : PC; }
static bool combat_player_controls(int64_t obj) { return obj==PC || obj==selected; }
static bool modern_party_detached(int64_t obj) { return apart[obj]; }
static int64_t critter_pc_leader_get(int64_t obj) { return obj==FOLLOWER || obj==NESTED || obj==DETACHED ? PC : 0; }
static int object_dist(int64_t a,int64_t b) { return place[a]>place[b]?place[a]-place[b]:place[b]-place[a]; }
static int running_speed=1,travel_speed=4;
static int64_t traveller;
static int64_t modern_map_travel_actor(void) { return traveller; }
static int64_t modern_map_travel_guide(int64_t obj,int64_t followed) { (void)obj;return followed && travel_speed>1 ? traveller : 0; }
""" + getter + distance + function(anim, "static bool anim_is_running(int64_t obj)") \
    + function(anim, "int anim_running_boost(int64_t obj, int64_t followed)") \
    + function(anim, "int64_t anim_pace_guide(int64_t obj, int64_t followed)") + actions + r"""
static struct { char label[40],value[40]; int left,right; bool less,more,enabled; float y; } shown;
static void option_choice(float x,float y,float w,const char* label,const char* value,
    int left,int right,bool less,bool more,bool on) {
    (void)x;(void)w;shown.y=y;shown.left=left;shown.right=right;shown.less=less;shown.more=more;shown.enabled=on;
    snprintf(shown.label,sizeof(shown.label),"%s",label);snprintf(shown.value,sizeof(shown.value),"%s",value);
}
static float draw(int options_tab,int i) {
    char value[256];float ox=0,row=100,ow=880;
    (void)ox;(void)ow;(void)value;
""" + row + r"""
    return row;
}
static int saves;
static void save_settings(void) { saves++; }
enum { MM_WINDOW_OPTIONS=9 };
static void act(int type,int options_tab,int action) {
    switch(action) {
""" + action + r"""
    }
}
static int reload(const char* line) {
    int value;char trailing;
    running_speed=1;
    if(""" + load + r"""
    return running_speed;
}
static void reset(void) {
    memset(pose,0,sizeof(pose));memset(place,0,sizeof(place));memset(fighting,0,sizeof(fighting));
    memset(concealed,0,sizeof(concealed));memset(apart,0,sizeof(apart));
    selected=0;network=turns=false;enabled=true;
}
int main(void) {
    const int speeds[]={1,2,4,8};
    for(int i=0;i<4;i++) {
        int speed=running_speed=speeds[i];
        reset();
        /* Running only: standing, walking and sneaking keep their pace. */
        for(int p=STAND;p<=RUN;p++) {pose[PC]=p;assert(anim_running_boost(PC,0)==(p==RUN?speed:1));}
        concealed[PC]=true;assert(anim_running_boost(PC,0)==1);concealed[PC]=false;
        /* Followers of the party keep pace, even over a short walk. */
        pose[FOLLOWER]=WALK;pose[NESTED]=RUN;
        assert(anim_running_boost(FOLLOWER,PC)==speed && anim_running_boost(NESTED,FOLLOWER)==speed);
        /* They take the runner's Speed only while it is multiplied. */
        assert(anim_pace_guide(FOLLOWER,PC)==(speed>1?PC:0) && anim_pace_guide(NESTED,FOLLOWER)==(speed>1?PC:0));
        assert(!anim_pace_guide(PC,0) && !anim_pace_guide(STRANGER,PC));
        /* A map route has its own rules. */
        traveller=PC;assert(anim_pace_guide(FOLLOWER,PC)==PC);travel_speed=1;assert(!anim_pace_guide(FOLLOWER,PC));
        traveller=0;travel_speed=4;
        fighting[FOLLOWER]=true;assert(!anim_pace_guide(FOLLOWER,PC));fighting[FOLLOWER]=false;
        /* The guide has stopped: stragglers sprint, then finish normally. */
        pose[PC]=STAND;pose[FOLLOWER]=RUN;place[FOLLOWER]=7;
        assert(anim_running_boost(FOLLOWER,PC)==speed);
        place[FOLLOWER]=6;assert(anim_running_boost(FOLLOWER,PC)==1);
        place[FOLLOWER]=30;pose[FOLLOWER]=WALK;assert(anim_running_boost(FOLLOWER,PC)==1);
        /* Nobody outside the party, whatever they do. */
        pose[PC]=pose[STRANGER]=pose[STRANGERS_MATE]=RUN;place[STRANGERS_MATE]=90;
        assert(anim_running_boost(STRANGER,0)==1 && anim_running_boost(STRANGER,PC)==1);
        assert(anim_running_boost(STRANGERS_MATE,STRANGER)==1);
        /* A companion's own movement counts only when the player gave it. */
        pose[FOLLOWER]=pose[DETACHED]=RUN;
        assert(anim_running_boost(FOLLOWER,0)==1);
        apart[DETACHED]=true;assert(anim_running_boost(DETACHED,0)==speed);
        /* A controlled companion leads: hero and others follow it. */
        reset();selected=FOLLOWER;pose[FOLLOWER]=RUN;pose[PC]=WALK;
        assert(anim_running_boost(FOLLOWER,0)==speed && anim_running_boost(PC,FOLLOWER)==speed);
        assert(anim_running_boost(NESTED,FOLLOWER)==speed);
        /* Any fight stops it at once, as do turns, multiplayer and Classic. */
        for(int who=PC;who<=FOLLOWER;who++) {
            fighting[who]=true;assert(anim_running_boost(who,0)==1);
            assert(who!=PC || anim_running_boost(FOLLOWER,0)==1);fighting[who]=false;
        }
        turns=true;assert(anim_running_boost(FOLLOWER,0)==1);turns=false;
        network=true;assert(anim_running_boost(FOLLOWER,0)==1);network=false;
        enabled=false;assert(anim_running_boost(FOLLOWER,0)==1);enabled=true;
        assert(anim_running_boost(FOLLOWER,0)==speed);
    }

    /* One row directly below Always Run, and only there. */
    reset();running_speed=1;
    for(int tab=0;tab<3;tab++)for(int i=0;i<8;i++)assert((draw(tab,i)==100+OPTIONS_GAME_ROW)==(tab==0 && i==6));
    const char* const names[]={"Normal","2×","4×","8×"};
    for(int i=0;i<4;i++) {
        assert(running_speed==speeds[i]);draw(0,6);
        assert(!strcmp(shown.label,"Running speed") && !strcmp(shown.value,names[i]) && shown.y==100);
        assert(shown.left==RUNNING_SPEED_LESS_ACTION && shown.right==RUNNING_SPEED_MORE_ACTION);
        assert(shown.less==(i>0) && shown.more==(i<3) && shown.enabled);
        act(MM_WINDOW_OPTIONS,0,RUNNING_SPEED_MORE_ACTION);
    }
    assert(running_speed==8 && saves==4);
    act(MM_WINDOW_OPTIONS,1,RUNNING_SPEED_LESS_ACTION);act(MM_WINDOW_OPTIONS+1,0,RUNNING_SPEED_LESS_ACTION);
    network=true;act(MM_WINDOW_OPTIONS,0,RUNNING_SPEED_LESS_ACTION);draw(0,6);
    assert(!shown.enabled && !shown.less && !shown.more && running_speed==8 && saves==4);network=false;
    for(int i=0;i<4;i++)act(MM_WINDOW_OPTIONS,0,RUNNING_SPEED_LESS_ACTION);
    assert(running_speed==1);

    /* Stored and read back; anything else falls back to normal. */
    for(int i=0;i<4;i++) {
        char line[80];running_speed=speeds[i];
        FILE* f=tmpfile();assert(f);
""" + save + r"""
        rewind(f);bool found=false;
        while(fgets(line,sizeof(line),f))if(!strncmp(line,"RunningSpeed=",13)){found=true;assert(reload(line)==speeds[i]);}
        fclose(f);assert(found && travel_speed==4);
    }
    const char* const bad[]={"RunningSpeed=0\n","RunningSpeed=3\n","RunningSpeed=16\n","RunningSpeed=8x\n","RunningSpeed=-2\n","RunningSpeed=\n"};
    for(unsigned i=0;i<sizeof(bad)/sizeof(*bad);i++)assert(reload(bad[i])==1);
    puts("PASS: running speed for the player's party only, outside combat, with its option and storage");
}
"""
with tempfile.TemporaryDirectory(prefix="arcanum-running-speed-") as folder:
    exe = Path(folder) / "test"
    subprocess.run([*shlex.split(os.environ.get("CC", "cc")), "-std=c17", "-Wall", "-Wextra", "-Werror",
                    "-x", "c", "-", "-o", str(exe)], input=code, text=True, check=True)
    subprocess.run([str(exe)], check=True)
