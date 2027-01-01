"""Force attack key: clicks on characters outside combat, everything it must leave alone, and its cursor."""
import os
from pathlib import Path
import shlex
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
source = (root / "source/src/ui/intgame.c").read_text(encoding="utf-8")

def body(signature):
    start = source.index("\n" + signature + "\n{") + 1
    return source[start:source.index("\n}", start)+2] + "\n"

start = source.index("static bool intgame_attack_mode(int64_t actor)\n{")
click = source[start:source.index("\n}", source.index("void sub_54ED30(TargetDescriptor* td)\n{", start))+2] + "\n"
click += body("static void intgame_refresh_cursor_internal(bool force)")
# A click on the ground never reaches sub_54ED30.
ground = source.index("&& !tig_kb_get_modifier(SDL_KMOD_SHIFT)) {", source.index("void intgame_process_event(TigMessage* msg)\n{"))
repeat = "if (intgame_force_attack_repeated(msg->data.mouse.repeat)) break;"
assert source.count(repeat) == 1
press = source.index("case TIG_MESSAGE_MOUSE_LEFT_BUTTON_DOWN:\n                " + repeat)
assert press < source.index("sub_54ED30(&td);", press) < source.index("case TIG_MESSAGE_MOUSE_LEFT_BUTTON_UP:", press)
ground = source[source.rindex("} else if (", 0, ground)+7:source.index("} else if (!dword_64C6D8) {", ground)]

def function(file, signature):
    text = (root / "source/src/game" / file).read_text(encoding="utf-8")
    start = text.index("\n" + signature + "\n{")
    return text[start:text.index("\n}", start)+2] + "\n"

hostility = function("combat.c", "bool combat_attacks_party(int64_t target, int64_t actor)")

code = r'''
#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>
typedef struct { bool is_loc; int64_t obj, loc; } TargetDescriptor;
typedef struct { struct { int64_t obj, loc; int data; } params[8]; } AnimGoalData;
typedef int AnimID;
typedef struct { int x, y; } TigMouseState;
typedef unsigned tig_art_id_t;
typedef struct { int num, type; char *str; } MesFileEntry, UiMessage;
enum { OBJ_HANDLE_NULL, OBJ_TYPE_PC, OBJ_TYPE_NPC, OBJ_TYPE_TRAP, OBJ_TYPE_PORTAL,
       OBJ_TYPE_CONTAINER, OBJ_TYPE_SCENERY, OBJ_TYPE_WALL, OBJ_TYPE_WEAPON,
       OBJ_TYPE_AMMO, OBJ_TYPE_ARMOR, OBJ_TYPE_GOLD, OBJ_TYPE_FOOD, OBJ_TYPE_SCROLL,
       OBJ_TYPE_KEY, OBJ_TYPE_KEY_RING, OBJ_TYPE_WRITTEN, OBJ_TYPE_GENERIC };
enum { OBJ_F_TYPE, OBJ_F_FLAGS, OBJ_F_SPELL_FLAGS, OBJ_F_CRITTER_FLAGS, OBJ_F_CURRENT_AID };
enum { OF_DESTROYED=1, OF_OFF=2, SDL_KMOD_SHIFT=1, SDL_KMOD_ALT=2, OSF_POLYMORPHED=4,
       OSF_STONED=8, OCF_PARALYZED=16, OCF_STUNNED=32, OSF_BODY_OF_AIR=64,
       OSF_SPOKEN_WITH_DEAD=128, UI_MSG_TYPE_FEEDBACK=1 };
enum { NONE, AG_TALK, AG_ATTACK, AG_ATTEMPT_ATTACK, AG_THROW_ITEM, AG_USE_OBJECT,
       AG_USE_CONTAINER, AG_PICKUP_ITEM, AG_MOVE_TO_TILE };
enum { AGDATA_TARGET_OBJ, AGDATA_TARGET_TILE, AGDATA_SCRATCH_OBJ, AGDATA_SCRATCH_VAL3, AG_ANIM_FIDGET=90,
       ITEM_INV_LOC_WEAPON, OBJ_F_LOCATION, OBJ_F_WEAPON_FLAGS, OWF_DEFAULT_THROWS=1,
       SDL_KMOD_CTRL=4, SDL_KMOD_NUM=8, SDL_SCANCODE_LALT, INTGAME_MODE_MAIN=0, INTGAME_MODE_SPELL,
       HIT_LOC_TORSO=0, HIT_LOC_HEAD, HIT_LOC_ARM, HIT_LOC_LEG, TIG_ART_WEAPON_TYPE_NO_WEAPON=0, TIG_OK=0 };
static int target_type_id=OBJ_TYPE_NPC, modifiers, goal, logged, flags;
static bool force_key, follower, always_run, auto_attack, online, animating, covered, off_world;
static int mode, shot, standing, running_goals, added;
static int64_t hovered, actor_id=1;
static bool armed, incoming, blocked, failed, lost_turn, invalid, realtime, dragging;
static bool surrendered, fighting, dead;
static int npc_focus;
static int64_t combat_input_actor(void) { return armed && lost_turn ? 3 : actor_id; }
static bool obj_handle_is_valid(int64_t obj) { return obj==1 || (actor_id==5 && obj==5) || obj==3 || obj==4 || (obj==2 && !(armed && invalid)); }
static int obj_field_int32_get(int64_t obj, int field) {
    assert(obj_handle_is_valid(obj));
    return field==OBJ_F_TYPE ? target_type_id : field==OBJ_F_FLAGS ? flags : 0;
}
static void combat_critter_activate_combat_mode(int64_t obj) {
    assert(obj==actor_id && (incoming || fighting || force_key) && !armed);
    armed=!failed;
    incoming=false;
    blocked=true; /* Camera focus blocks subsequent clicks. */
}
static void combat_log_engagement(int64_t actor, int64_t target, const char* outcome) {
    assert(actor==actor_id && target==2);
    logged=!strcmp(outcome,"attack") ? 1
         : !strcmp(outcome,"forced_attack") ? 3 : !strcmp(outcome,"forced_cancelled") ? -3 : -1;
    if(logged==-1)assert(!strcmp(outcome,"cancelled"));
}
#define ai_surrendered(obj,out) (surrendered)
#define ai_is_fighting(obj) (fighting)
#define obj_field_handle_get(obj,field) (npc_focus)
#define critter_party_same(a,b) ((a)==3 && (b)==1)
#define tig_net_is_active() (online)
#define combat_critter_is_combat_mode_active(obj) (armed)
#define combat_turn_based_is_active() (armed && !realtime)
#define combat_realtime_active() (armed && realtime)
#define combat_player_controls(obj) ((obj)==actor_id)
#define combat_input_ready(obj) (!blocked)
#define anim_is_attacking(obj,id,actor) (incoming)
#define obj_type_is_critter(t) ((t)==OBJ_TYPE_NPC || (t)==OBJ_TYPE_PC)
#define critter_is_active(obj) true
#define critter_is_dead(obj) (dead)
#define player_is_pc_obj(obj) false
#define player_is_local_pc_obj(obj) ((obj)==1)
#define critter_pc_leader_get(obj) (follower ? 1 : 0)
#define tig_kb_get_modifier(m) (modifiers & (m))
#define modern_alt_key(companion) ((companion) ? false : (modifiers & SDL_KMOD_ALT) != 0)
#define tig_kb_is_key_pressed(key) false
#define inven_ui_drag_item_obj_get() (dragging ? 4 : 0)
#define hotkey_ui_is_dragging() false
#define hotkey_ui_cancel_drag() ((void)0)
#define sub_573740(obj,flag) ((void)0)
#define sub_573840() ((void)0)
#define intgame_refresh_cursor() ((void)0)
#define obj_field_int64_get(obj,f) 0
#define mes_get_msg(file,msg) ((msg)->str=NULL)
#define intgame_message_window_display_msg(msg) ((void)0)
#define sub_4445A0(actor,obj) ((void)0)

#define intgame_mode_get() (mode)
#define combat_log_object_attack(...) assert(false) /* Objects are never attacked here. */
#define modern_force_attack_key() (force_key)
#define modern_aim_choice(target) 0
#define modern_hover_target() 0
#define modern_aim_key(location) (shot==(location)+1)
#define modern_aim_choice(target) HIT_LOC_TORSO
#define modern_hover_target() OBJ_HANDLE_NULL
#define object_hover_obj_get() (hovered)
#define tig_mouse_get_state(m) ((m)->x=(m)->y=1,TIG_OK)
#define sub_5518C0(x,y) (!off_world)
#define modern_ui_covers_pointer() (covered)
#define get_always_run(obj) (always_run)
/* Goal submission: the outcome is the goal, and whether it stands still or runs. */
static bool sub_44D500(AnimGoalData* data,int64_t obj,int anim) {
    assert(obj==actor_id);memset(data,0,sizeof(*data));goal=anim;return true;
}
static bool anim_goal_add_ex(AnimGoalData* d,AnimID* id,unsigned f) {
    assert(d->params[AGDATA_TARGET_OBJ].obj==2);added++;*id=7;standing=(f&0x100)!=0;running_goals=(f&0x40)!=0;return true;
}
#define anim_goal_add(d,id) anim_goal_add_ex(d,id,0)
#define anim_subgoal_add(id,d,file,line) (added++,true)
static void sub_436C50(AnimID id) { assert(id==7);standing=1; }
static void turn_on_running(AnimID id) { assert(id==7);running_goals=1; }
#define sub_436ED0(id) ((void)0)
#define combat_auto_attack_get(obj) (auto_attack)
#define sub_44E6F0(obj,d) false
#define sub_424070(obj,a,b,c) true
static bool sub_423300(int64_t obj,AnimID* id) { (void)obj;if(id)*id=7;return animating; }
#define anim_is_current_goal_type(obj,type,id) (*(id)=7,true)
#define anim_id_is_equal(a,b) (*(a)==*(b))
#define num_goal_subslots_in_use(id) 1
#define is_anim_forever(id) true
#define modern_combat_rejected(a,b,c,d) assert(false)
#define item_wield_get(obj,loc) 0
#define modern_weapon_usable(obj,w) true
#define intgame_weapon_refused(a,w,t,n) ((void)(t),false)
#define combat_out_of_ammo(a,w,t) ((void)0)
#define modern_combat_event(a,b,t) ((void)0)
#define modern_equipped_throw(w) false
#define anim_goal_throw_dagger(a,b,c) ((void)0)
#define item_check_remove(w) true
#define item_find_first_matching_prototype(a,w) 0
#define item_remove(w) ((void)0)
#define anim_goal_throw_item(a,b,loc) ((void)0)
/* Ground clicks. */
static int moves;
#define anim_goal_run_to_tile(obj,loc) (moves++,true)
#define anim_goal_move_to_tile(obj,loc) (moves++,true)
#define settings_get_value(s,k) (always_run)
#define sub_436CF0() ((void)0)
/* Cursor. */
static int cursor_art, cursor_sets;
static const int intgame_mode_cursors[]={-1,777};
#define player_get_local_pc_obj() 1
#define tig_art_critter_id_weapon_get(id) TIG_ART_WEAPON_TYPE_NO_WEAPON
#define tig_mouse_cursor_get_art_id() (cursor_art)
#define tig_art_interface_id_create(n,a,b,c,id) (*(id)=(n))
static void tig_mouse_cursor_set_art_id(int id) { cursor_art=id;cursor_sets++; }
#define sub_5736E0() ((void)0)
static void modern_intgame_cursor_sync(void);
''' + hostility + click + r'''
static void modern_intgame_cursor_sync(void) { if(!dragging)intgame_refresh_cursor_internal(false); }
static void click_ground(void) {
    TargetDescriptor td={.is_loc=true};
    int64_t pc_obj=1;
    bool dword_64C6D8=false;
    ''' + ground + r'''
}
static void check(bool combat, bool attacking, int expected, int engagement) {
    TargetDescriptor target={false,2};
    armed=combat; incoming=attacking; blocked=false; logged=0; goal=NONE;
    added=standing=running_goals=0;
    sub_54ED30(&target);
    assert(goal==expected && logged==engagement);
}
/* The world's button messages: a held button repeats its press. */
static void press(bool repeated) {
    TargetDescriptor target={false,2};
    if(!intgame_force_attack_repeated(repeated))sub_54ED30(&target);
}
static void held_button(void) {
    force_key=true; modifiers=SDL_KMOD_SHIFT; realtime=true;
    armed=blocked=false; logged=added=0; goal=NONE;
    press(false); assert(goal==AG_ATTACK && logged==3 && !standing && added==1);
    for(int i=0;i<5;i++)press(true);
    assert(goal==AG_ATTACK && !standing && added==1);
    /* Releasing the key first does not turn the rest of the press into orders. */
    modifiers=0; force_key=false; press(true); assert(added==1);
    /* The next press is an ordinary combat click again, and so are its repeats. */
    modifiers=SDL_KMOD_SHIFT; force_key=true;
    press(false); assert(goal==AG_ATTEMPT_ATTACK && standing && added==2);
    press(true); assert(added==3);
    force_key=realtime=false; modifiers=0;
}
/* Left Shift is the default force key, so its modifier is set as well. */
static void force_attack(void) {
    force_key=true; modifiers=SDL_KMOD_SHIFT;
    for(int i=0;i<16;i++) {
        realtime=i&1; auto_attack=i&2; animating=i&4; online=i&8;
        check(false,false,AG_ATTACK,3);
        assert(armed && !standing && (added==1));
        if(!animating || realtime)assert(running_goals);
    }
    online=animating=auto_attack=false;
    /* A key that is not Shift gives the same attack. NumLock still walks and Ctrl runs. */
    modifiers=0; check(false,false,AG_ATTACK,3); assert(!standing && running_goals);
    modifiers=SDL_KMOD_SHIFT|SDL_KMOD_NUM; check(false,false,AG_ATTACK,3); assert(!standing && !running_goals);
    modifiers|=SDL_KMOD_CTRL; check(false,false,AG_ATTACK,3); assert(!standing && running_goals);
    modifiers=SDL_KMOD_SHIFT;
    /* The controlled companion attacks, and an attacker is still answered. */
    actor_id=5; check(false,false,AG_ATTACK,3); realtime=false; check(false,false,AG_ATTACK,3); actor_id=1;
    check(false,true,AG_ATTACK,3); assert(!standing);
    /* Combat mode keeps Shift as an attack without approach. */
    realtime=true;
    for(int held=0;held<2;held++) {
        force_key=held; check(true,false,AG_ATTEMPT_ATTACK,0); assert(standing);
        modifiers=0; check(true,false,AG_ATTACK,0); assert(!standing); modifiers=SDL_KMOD_SHIFT;
    }
    realtime=false;
    /* No key: talk, even with Shift when another key is assigned. */
    force_key=false; check(false,false,AG_TALK,0); assert(!armed && standing);
    modifiers=0; check(false,false,AG_TALK,0); assert(!armed && !standing);
    force_key=true; modifiers=SDL_KMOD_SHIFT;
    failed=true; check(false,false,NONE,-3); failed=false;
    lost_turn=true; check(false,false,NONE,-3); lost_turn=false;
    invalid=true; check(false,false,NONE,-3); invalid=false;
    follower=true; check(false,false,AG_TALK,0); assert(!armed); follower=false;
    mode=INTGAME_MODE_SPELL; check(false,false,AG_TALK,0); assert(!armed); mode=0;
    dragging=true; check(false,false,AG_THROW_ITEM,0); assert(!armed); dragging=false;
    /* Everything else gives the same goal, stance and mode with and without the key. */
    static const int kinds[][2]={{OBJ_TYPE_PORTAL,AG_USE_OBJECT},{OBJ_TYPE_CONTAINER,AG_USE_CONTAINER},
        {OBJ_TYPE_SCENERY,AG_USE_OBJECT},{OBJ_TYPE_WALL,NONE},{OBJ_TYPE_WEAPON,AG_PICKUP_ITEM},{OBJ_TYPE_GOLD,AG_PICKUP_ITEM}};
    for(int held=0;held<2;held++) {
        force_key=held;
        for(int i=0;i<6;i++) {
            target_type_id=kinds[i][0]; check(false,false,kinds[i][1],0); assert(!armed && standing==(kinds[i][1]!=NONE));
        }
        target_type_id=OBJ_TYPE_NPC; dead=true; check(false,false,AG_USE_CONTAINER,0); assert(!armed && standing); dead=false;
        /* A Shift + click that misses the character neither moves nor attacks. */
        moves=0; goal=NONE; armed=false; click_ground(); assert(!moves && goal==NONE && !armed);
        modifiers=0; click_ground(); assert(moves==1); modifiers=SDL_KMOD_SHIFT;
    }
    force_key=false; modifiers=0;
}
static void cursor(int64_t object,int art) {
    hovered=object;
    for(int i=0;i<3;i++) { intgame_force_attack_cursor_sync(1); modern_intgame_cursor_sync(); }
    assert(cursor_art==art);
}
static void force_cursor(void) {
    armed=incoming=false; cursor_art=cursor_sets=0;
    cursor(2,0); assert(!cursor_sets);
    force_key=true;
    cursor(2,353); cursor(2,353); assert(cursor_sets==1); /* No flicker. */
    shot=HIT_LOC_HEAD; cursor(2,818); shot=0; cursor(2,353);
    cursor(0,0); cursor(2,353);
    follower=true; cursor(2,0); follower=false; cursor(2,353);
    dead=true; cursor(2,0); dead=false;
    flags=OF_OFF; cursor(2,0); flags=0;
    target_type_id=OBJ_TYPE_CONTAINER; cursor(2,0);
    target_type_id=OBJ_TYPE_WEAPON; cursor(2,0); target_type_id=OBJ_TYPE_NPC;
    covered=true; cursor(2,0); covered=false;
    off_world=true; cursor(2,0); off_world=false;
    cursor(2,353); force_key=false; cursor(2,0);
    /* The classic interface only has the transition check. */
    force_key=true; cursor_sets=0;
    for(int i=0;i<5;i++)intgame_force_attack_cursor_sync(1);
    assert(cursor_art==353 && cursor_sets==1);
    force_key=false; intgame_force_attack_cursor_sync(1); assert(cursor_art==0 && cursor_sets==2);
}
int main(void) {
    force_attack();
    held_button();
    force_cursor();
}
'''

with tempfile.TemporaryDirectory(prefix="arcanum-force-") as directory:
    path = Path(directory)
    (path / "force.c").write_text(code, encoding="utf-8")
    cc = shlex.split(os.environ.get("CC", "cc"))
    subprocess.run([*cc, "-std=c17", str(path / "force.c"), "-o", str(path / "force")], check=True)
    subprocess.run([str(path / "force")], check=True)
