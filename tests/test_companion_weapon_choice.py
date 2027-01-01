"""Weapons the player chooses for companions, with the production selection code."""
import os
import re
import shlex
import subprocess
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
src = root / "source/src"


def read(name):
    return (src / name).read_text(encoding="utf-8")


def between(text, start, end):
    assert text.count(start) >= 1, start
    begin = text.index(start)
    return text[begin:text.index(end, begin)]


def body(text, start):
    return between(text, start, "\n}\n") + "\n}\n"


item, ai, expert, game = (read("game/" + n) for n in
                          ("item.c", "ai.c", "modern_combat_ai.c", "gamelib.c"))
module = re.sub(r'#include .*\n', "", read("game/modern_weapon_choice.c"))
header = re.sub(r'#include .*\n', "", read("game/modern_weapon_choice.h"))
wield_best = body(item, "void item_wield_best(int64_t critter_obj")
swap_check = between(ai, "    // Swap between the player's chosen weapons", "    if ((npc_flags & (ONF_CHECK_WIELD | ONF_CHECK_WEAPON)) && ai_expert")
planner = body(expert, "static bool protected_weapon(") + body(expert, "static void inventory_weapon(") \
    + body(expert, "static void inventory_weapons(")
planner_choice = between(expert, "    inventory_weapons(s);\n    if", "    if (!s->weapon_count) s->range=1;")
planner_ready = between(expert, "        if (s->weapon!=a.item) {", "            if (!can_act(s)")

# Hooks around the player's equipment input. Everything else that equips an
# item is automatic and must stay outside them.
inventory, hud = read("ui/inven_ui.c"), read("ui/intgame.c")
wrapper = body(inventory, "bool inven_ui_message_filter(TigMessage* msg)\n{")
assert re.search(r"input_begin\(inven_ui_pc_obj, qword_6813A8\);\s+bool handled = inven_ui_handle_message\(msg\);\s+"
                 r"modern_weapon_choice_input_end\(inven_ui_drag_item_obj\);", wrapper)
gamepad = body(inventory, "bool modern_inventory_gamepad_equip(")
assert gamepad.index("input_begin(owner") < gamepad.index("item_wield_set(item, slot)") < gamepad.index("input_end(")
assert "return" not in between(gamepad, "modern_weapon_choice_input_begin", "modern_weapon_choice_input_end")
assert re.search(r"input_begin\(pc_obj, OBJ_HANDLE_NULL\);\s+sub_550000\(pc_obj, hotkey, ITEM_INV_LOC_WEAPON\);\s+"
                 r"modern_weapon_choice_input_end\(inven_ui_drag_item_obj_get\(\)\);", hud)
callers = {p.relative_to(src).as_posix() for p in src.rglob("*") if p.suffix in (".c", ".inc")
           and "modern_weapon_choice_input_begin(" in p.read_text(encoding="utf-8", errors="replace")}
assert callers == {"game/modern_weapon_choice.c", "ui/inven_ui.c", "ui/intgame.c"}, callers
assert "modern_weapon_choice_moved(item_obj, parent_obj);" in body(item, "void item_insert(")
attack = body(read("game/anim.c"), "bool sub_4294A0(AnimRunInfo* run_info)\n{")
assert attack.index("modern_weapon_choice_interrupts(actor, target)) return false;") < attack.index("sub_4294F0(actor, target)")
assert "if (*remaining == 0) return !modern_weapon_choice_interrupts(obj, target);" \
    in body(read("game/anim.c"), "static bool attack_repeat_allowed(")
assert "modern_weapon_choice_moved(obj, OBJ_HANDLE_NULL);" in body(read("game/object.c"), "void object_drop(")

# Per-game state: cleared with the companions journal, saved and loaded beside it.
assert game.count("modern_companions_reset();\n    modern_weapon_choice_reset();") == 2
assert game.count("modern_companions_save() && modern_weapon_choice_save()") == 2
load = between(game, "static bool gamelib_load_internal(", "\n}\n")
assert load.index("modern_weapon_choice_reset();") < load.index("modern_weapon_choice_load();") < load.rindex("in_load = false;")

# The padlock is drawn in both views, handled before the item below it, and explained.
panels, mark = read("ui/modern_panels.inc"), read("ui/modern_weapon_mark.inc")
assert panels.count("weapon_mark(obj,") == 2 and "weapon_mark_hint();" in panels
event = between(panels, "static bool panels_event(", "\n}\n")
assert event.index("weapon_mark_event(event)") < event.index("binding_event(event))return true")
assert 'tr("Arme choisie.' in mark and '"Chosen weapon. Click to let the companion decide."' in mark

fixture = r'''
#include <assert.h>
#include <limits.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
typedef uint64_t Uint64;
#define SDL_zeroa(x) memset(x,0,sizeof(x))
#define SDL_zerop(x) memset(x,0,sizeof(*(x)))
#define SDL_arraysize(x) (sizeof(x)/sizeof((x)[0]))
#define SDL_max(a,b) ((a)>(b)?(a):(b))
static Uint64 ticks=1;
#define SDL_GetTicks() ticks
#define OBJ_HANDLE_NULL 0
enum { OID_TYPE_NULL, OID_TYPE_A, OID_TYPE_GUID, OID_TYPE_P };
typedef struct { int16_t type, pad; int pad2; union { int64_t h; char g[16]; } d; } ObjectID;
enum { HERO=1, GUARD, STRAY, ENEMY, CHEST, WOLF, SWORD=10, AXE, PISTOL, RIFLE, KNIFE, SHIELD, GREATSWORD, RING, OBJECTS };
enum { OBJ_TYPE_WEAPON=1, OBJ_TYPE_ARMOR, OBJ_TYPE_CONTAINER, OBJ_TYPE_PC, OBJ_TYPE_NPC };
enum { OBJ_F_TYPE, OBJ_F_SPELL_FLAGS, OBJ_F_CRITTER_FLAGS, OBJ_F_NPC_FLAGS, OBJ_F_WEAPON_RANGE, OBJ_F_WEAPON_AMMO_CONSUMPTION,
       OBJ_F_WEAPON_FLAGS, OBJ_F_ITEM_FLAGS, OBJ_F_LOCATION, OBJ_F_CRITTER_INVENTORY_NUM, OBJ_F_CRITTER_INVENTORY_LIST_IDX,
       OBJ_F_SCRIPTS_IDX, FIELDS };
enum { OSF_SUMMONED=1, OSF_FAMILIAR=2, OSF_MIND_CONTROLLED=4, OCF_ANIMAL=8, OCF_CRIPPLED_ARMS_ONE=16, OCF_CRIPPLED_ARMS_BOTH=32,
       ONF_CHECK_WIELD=64, ONF_CHECK_WEAPON=128, OWF_DEFAULT_THROWS=1, OWF_TWO_HANDED=2, OIF_NO_DISPLAY=4 };
enum { ITEM_CANNOT_OK, ITEM_CANNOT_NO_FREE_HAND, ITEM_CANNOT_BROKEN, ITEM_CANNOT_WRONG_TYPE, ITEM_CANNOT_OTHER };
enum { ITEM_INV_LOC_WEAPON=1004, ITEM_INV_LOC_SHIELD=1005 };
#define IS_WEAR_INV_LOC(l) ((l)>=1000)
enum { SKILL_MELEE, SKILL_THROWING, SKILL_FIREARMS, BASIC_SKILL_MELEE=0 };
enum { TIG_ART_AMMO_TYPE_COUNT=4 };
typedef int DamageType;
#define DAMAGE_TYPE_COUNT 1
#define IS_TECH_SKILL(s) ((s)==SKILL_FIREARMS)
#define GET_TECH_SKILL(s) 0
#define GET_BASIC_SKILL(s) (s)
#define tech_skill_level_for_weapon(c,s,w) 1
#define tech_skill_effectiveness_for_weapon(c,s,t,w) 100
#define basic_skill_level(c,s) 1
#define basic_skill_effectiveness(c,s,t) 100
#define tech_skill_training_get(c,s) 0
#define basic_skill_training_get(c,s) 0
#define combat_weapon_cost(c,w) 1
#define item_worth(i) 1
typedef unsigned PathFlags;
enum { PATH_FLAG_0x0002=2, PATH_FLAG_0x0004=4 };
typedef struct { int64_t obj,from,to; int max_rotations; int8_t* rotations; PathFlags flags; int field_24; } PathCreateInfo;

static struct Object { int f[FIELDS]; int64_t bag[16]; int64_t parent, x; int slot; bool gone, unloaded, broken, untrained, stuck; int damage, ammo; ObjectID id; } o[OBJECTS];
static int ammo_left, path_result; static bool path_done=true, network, turn_based, manual_turn;
static int64_t selected; static int path_calls;
static char events[256];

static bool tig_net_is_active(void) { return network; }
static bool obj_handle_is_valid(int64_t h) { return h>0 && h<OBJECTS && !o[h].gone && !o[h].unloaded; }
static int obj_field_int32_get(int64_t h,int f) { assert(obj_handle_is_valid(h)); return o[h].f[f]; }
static void obj_field_int32_set(int64_t h,int f,int v) { assert(obj_handle_is_valid(h)); o[h].f[f]=v; }
static int64_t obj_field_int64_get(int64_t h,int f) { assert(f==OBJ_F_LOCATION); return o[h].x; }
static int64_t obj_arrayfield_handle_get(int64_t h,int f,int i) { assert(i<o[h].f[OBJ_F_CRITTER_INVENTORY_NUM]); return o[h].bag[i]; }
static int obj_arrayfield_length_get(int64_t h,int f) { return 0; }
static ObjectID obj_get_id(int64_t h) { return o[h].id; }
static bool objid_is_valid(ObjectID a) { return a.type>=0 && a.type<4; }
static bool objid_is_equal(ObjectID a,ObjectID b) { return a.type==b.type && a.d.h==b.d.h; }
static int64_t obj_pool_perm_lookup(ObjectID id) {
    for(int i=1;i<OBJECTS;i++) if(id.type && obj_handle_is_valid(i) && objid_is_equal(o[i].id,id)) return i;
    return 0;
}
static int64_t critter_pc_leader_get(int64_t h) { return o[h].f[OBJ_F_SCRIPTS_IDX]; }
static bool player_is_local_pc_obj(int64_t h) { return h==HERO; }
static int64_t modern_party_selected(void) { return selected; }
static bool combat_turn_based_is_active(void) { return turn_based; }
static bool combat_realtime_active(void) { return !turn_based; }
static int settings, expert_allies;
#define MODERN_ALLY_AI_KEY 0
#define settings_get_value(s,k) ((void)(s),expert_allies)
static bool combat_player_controls(int64_t h) { return !turn_based || manual_turn; }
static bool item_parent(int64_t i,int64_t* p) { *p=o[i].parent; return o[i].parent!=0; }
static int item_inventory_location_get(int64_t i) { return o[i].slot; }
static int64_t item_wield_get(int64_t c,int slot) {
    for(int i=0;i<o[c].f[OBJ_F_CRITTER_INVENTORY_NUM];i++) if(o[o[c].bag[i]].slot==slot) return o[c].bag[i];
    return 0;
}
static int sub_464D20(int64_t i,int slot,int64_t c) {
    if(o[i].broken) return ITEM_CANNOT_BROKEN;
    if((o[i].f[OBJ_F_TYPE]==OBJ_TYPE_WEAPON ? ITEM_INV_LOC_WEAPON : i==SHIELD ? ITEM_INV_LOC_SHIELD : 0)!=slot) return ITEM_CANNOT_WRONG_TYPE;
    if(slot==ITEM_INV_LOC_WEAPON && (o[i].f[OBJ_F_WEAPON_FLAGS]&OWF_TWO_HANDED) && item_wield_get(c,ITEM_INV_LOC_SHIELD)) return ITEM_CANNOT_NO_FREE_HAND;
    if(i==SHIELD && item_wield_get(c,ITEM_INV_LOC_WEAPON) && (o[item_wield_get(c,ITEM_INV_LOC_WEAPON)].f[OBJ_F_WEAPON_FLAGS]&OWF_TWO_HANDED)) return ITEM_CANNOT_NO_FREE_HAND;
    return ITEM_CANNOT_OK;
}
static int item_check_remove(int64_t i) { return o[i].stuck ? ITEM_CANNOT_OTHER : ITEM_CANNOT_OK; }
static int item_check_insert(int64_t i,int64_t c,int* loc) { return ITEM_CANNOT_OK; }
static bool modern_weapon_usable(int64_t c,int64_t w) { return !w || !o[w].untrained; }
static bool modern_npc_intrinsic_ammo(int64_t c,int64_t w) { return false; }
static int item_weapon_ammo_type(int64_t w) { return w && o[w].ammo ? 1 : 10000; }
static int item_ammo_quantity_get(int64_t c,int t) { return ammo_left; }
static int item_weapon_skill(int64_t w) { return !w ? SKILL_MELEE : w==KNIFE ? SKILL_THROWING : o[w].ammo ? SKILL_FIREARMS : SKILL_MELEE; }
static int item_weapon_range(int64_t w,int64_t c) { return w ? o[w].f[OBJ_F_WEAPON_RANGE] : 1; }
static void item_weapon_damage(int64_t w,int64_t c,int t,int s,bool x,int* a,int* b) { *a=*b=w?o[w].damage:1; }
static int64_t object_dist(int64_t a,int64_t b) { return llabs(o[a].x-o[b].x); }
static bool location_in_dir(int64_t l,int d,int64_t* out) { *out=l+d; return true; }
static bool critter_can_open_portals(int64_t c) { return true; }
static bool critter_can_jump_window(int64_t c) { return true; }
static int path_make_to_goals_timed(PathCreateInfo* p,const int64_t* g,int n,int ms) { path_calls++; return path_result; }
static bool path_last_search_exhausted(void) { return path_done; }
static void gamelib_save_log(const char* e,const char* d) { snprintf(events,sizeof events,"%s %s",e,d); }

typedef FILE TigFile;
static char folder[512];
static const char* local(const char* p) { static char b[1024]; snprintf(b,sizeof b,"%s/%s",folder,strrchr(p,'\\')+1); return b; }
static bool tig_file_exists(const char* p,void* i) { return access(local(p),F_OK)==0; }
static int tig_file_remove(const char* p) { return remove(local(p)); }
#define tig_file_fopen(p,m) fopen(local(p),m)
#define tig_file_fwrite fwrite
#define tig_file_fread fread
#define tig_file_fclose fclose
#define tig_file_ftell ftell
static long tig_file_filelength(FILE* f) { long at=ftell(f); fseek(f,0,SEEK_END); long n=ftell(f); fseek(f,at,SEEK_SET); return n; }
'''
inventory_code = r'''
/* Bag changes report to the module and ask the companion to look again, as item_insert does. */
static void take(int64_t i) {
    int64_t p=o[i].parent; int n=o[p].f[OBJ_F_CRITTER_INVENTORY_NUM],k=0;
    while(o[p].bag[k]!=i) k++;
    memmove(&o[p].bag[k],&o[p].bag[k+1],(size_t)(n-k-1)*sizeof(int64_t));
    o[p].f[OBJ_F_CRITTER_INVENTORY_NUM]--; o[i].slot=-1; o[p].f[OBJ_F_NPC_FLAGS]|=ONF_CHECK_WIELD;
}
static void put(int64_t i,int64_t p,int slot) {
    o[p].bag[o[p].f[OBJ_F_CRITTER_INVENTORY_NUM]++]=i; o[i].parent=p; o[i].slot=slot;
    modern_weapon_choice_moved(i,p); o[p].f[OBJ_F_NPC_FLAGS]|=ONF_CHECK_WIELD;
}
static void drop(int64_t i) { take(i); modern_weapon_choice_moved(i,0); o[i].parent=0; }
static bool sub_464C50(int64_t c,int slot) {
    int64_t i=item_wield_get(c,slot); if(i){ if(o[i].stuck) return false; take(i); put(i,c,0); } return true;
}
static int64_t dog; static bool item_is_party_dog(int64_t c) { return c==dog; }
static bool item_wield_set(int64_t i,int slot) {
    int64_t c=o[i].parent,old=item_wield_get(c,slot);
    if(old==i) return true;
    if(sub_464D20(i,slot,c)!=ITEM_CANNOT_OK || (old && o[old].stuck)) return false;
    take(i); if(old){ take(old); put(old,c,0); } put(i,c,slot); return true;
}
'''
checks = r'''
typedef struct { int64_t item; int skill,cost,range,shots,training,damage[1]; } AiWeapon;
typedef struct { bool switched; } AiMemory;
enum { MAX_WEAPONS=8 };
typedef struct { struct { int64_t actor,focus; bool ally; } profile; AiMemory* history; int64_t weapon; AiWeapon weapons[MAX_WEAPONS]; int weapon_count,range; bool any_weapon; } AiWorldSnapshot;
#define expired(s) false
static bool protected_item(int64_t i) { return i==AXE; }
@PLANNER@
static int planned; static int64_t plan[MAX_WEAPONS];
static void expert_plan(int64_t actor,int64_t target) {
    AiMemory memory={0}; AiWorldSnapshot snapshot={.profile={actor,target,true},.history=&memory,.weapon=item_wield_get(actor,ITEM_INV_LOC_WEAPON)},*s=&snapshot;
@PLANNER_CHOICE@
    planned=s->weapon_count; for(int i=0;i<planned;i++) plan[i]=s->weapons[i].item;
}
static bool offers(int64_t w) { for(int i=0;i<planned;i++) if(plan[i]==w) return true; return false; }
static bool expert_ready(int64_t actor,int64_t w) {
    struct { int64_t weapon; } snapshot={item_wield_get(actor,ITEM_INV_LOC_WEAPON)},*s=&snapshot; struct { int64_t item; } a={w};
@PLANNER_READY@
        }
    return true;
}
enum { AI_DANGER_SOURCE_TYPE_NONE, AI_DANGER_SOURCE_TYPE_COMBAT_FOCUS };
typedef struct { int64_t obj,danger_source; int danger_type; } Ai;
/* One look at the equipment by the original companion AI. */
static int64_t think(int64_t c,int64_t target) {
    Ai data={c,target,target?AI_DANGER_SOURCE_TYPE_COMBAT_FOCUS:AI_DANGER_SOURCE_TYPE_NONE},*ai=&data; unsigned npc_flags=o[c].f[OBJ_F_NPC_FLAGS];
@SWAP_CHECK@
    if(npc_flags&(ONF_CHECK_WIELD|ONF_CHECK_WEAPON)) item_wield_best(c,ITEM_INV_LOC_WEAPON,target);
    o[c].f[OBJ_F_NPC_FLAGS]&=~(ONF_CHECK_WIELD|ONF_CHECK_WEAPON);
    return item_wield_get(c,ITEM_INV_LOC_WEAPON);
}
static void equip(int64_t w) {
    modern_weapon_choice_input_begin(HERO,o[w].parent); assert(item_wield_set(w,ITEM_INV_LOC_WEAPON)); modern_weapon_choice_input_end(0);
}
static void unequip(int64_t c) {
    modern_weapon_choice_input_begin(HERO,c); assert(sub_464C50(c,ITEM_INV_LOC_WEAPON)); modern_weapon_choice_input_end(0);
}
static void weapon(int i,int damage,int range,int ammo,int flags) {
    o[i].f[OBJ_F_TYPE]=OBJ_TYPE_WEAPON; o[i].damage=damage; o[i].f[OBJ_F_WEAPON_RANGE]=range; o[i].ammo=ammo;
    o[i].f[OBJ_F_WEAPON_AMMO_CONSUMPTION]=ammo; o[i].f[OBJ_F_WEAPON_FLAGS]=flags;
}
static void scene(void) {
    modern_weapon_choice_reset(); memset(o,0,sizeof o); ammo_left=10; path_result=5; path_done=true; network=turn_based=manual_turn=false; selected=0; ticks+=10000;
    for(int i=1;i<OBJECTS;i++) o[i].id=(ObjectID){.type=OID_TYPE_GUID,.d.h=1000+i};
    o[HERO].f[OBJ_F_TYPE]=OBJ_TYPE_PC; o[CHEST].f[OBJ_F_TYPE]=OBJ_TYPE_CONTAINER;
    for(int i=GUARD;i<=WOLF;i++) if(i!=CHEST) o[i].f[OBJ_F_TYPE]=OBJ_TYPE_NPC;
    o[GUARD].f[OBJ_F_SCRIPTS_IDX]=o[WOLF].f[OBJ_F_SCRIPTS_IDX]=HERO; o[WOLF].f[OBJ_F_CRITTER_FLAGS]=OCF_ANIMAL; o[ENEMY].x=1;
    weapon(SWORD,5,1,0,0); weapon(AXE,20,1,0,0); weapon(PISTOL,4,8,1,0); weapon(RIFLE,15,12,1,0); weapon(KNIFE,2,6,0,0);
    weapon(GREATSWORD,8,1,0,OWF_TWO_HANDED); o[SHIELD].f[OBJ_F_TYPE]=o[RING].f[OBJ_F_TYPE]=OBJ_TYPE_ARMOR;
    put(SWORD,GUARD,0); put(AXE,GUARD,0); put(PISTOL,GUARD,0); put(RIFLE,GUARD,0);
}
static bool save_file(void) { return tig_file_exists(CHOICE_FILE,NULL); }

int main(int argc,char** argv) {
    snprintf(folder,sizeof folder,"%s",argv[1]);
    int64_t w;

    /* Never chosen: the strongest weapon in reach, and equipment changed by scripts or the AI is no choice. */
    scene(); assert(think(GUARD,ENEMY)==AXE);
    assert(item_wield_set(SWORD,ITEM_INV_LOC_WEAPON) && !modern_weapon_choice_any(GUARD));
    put(RING,GUARD,0); assert(think(GUARD,ENEMY)==AXE);
    o[ENEMY].x=10; put(KNIFE,GUARD,0); assert(think(GUARD,ENEMY)==RIFLE);
    assert(think(GUARD,ENEMY)==RIFLE && !modern_weapon_choice_pending(GUARD,ENEMY));
    assert(modern_weapon_choice(GUARD,ENEMY,&w)==MODERN_WEAPON_AUTOMATIC && !path_calls);
    expert_plan(GUARD,ENEMY); assert(planned==4 && !offers(AXE) && offers(SWORD) && offers(PISTOL));

    /* Dog equips nothing by himself, not even a weapon chosen before that rule. */
    scene(); dog=GUARD; assert(!think(GUARD,ENEMY)); dog=0;
    scene(); equip(SWORD); take(SWORD); put(SWORD,GUARD,0); dog=GUARD; assert(!think(GUARD,ENEMY)); dog=0;

    /* A choice survives bag changes. */
    scene(); equip(SWORD); assert(modern_weapon_choice_marked(SWORD) && !modern_weapon_choice_marked(AXE));
    put(RING,GUARD,0); assert(think(GUARD,0)==SWORD && think(GUARD,ENEMY)==SWORD);
    take(RING); assert(think(GUARD,ENEMY)==SWORD);
    /* Someone else taking the weapon out of their hand does not end it. */
    assert(item_wield_set(AXE,ITEM_INV_LOC_WEAPON) && think(GUARD,ENEMY)==SWORD);

    /* Choosing again replaces the weapon of the same kind only. */
    equip(AXE); assert(modern_weapon_choice_marked(AXE) && !modern_weapon_choice_marked(SWORD));
    equip(PISTOL); assert(modern_weapon_choice_marked(AXE) && modern_weapon_choice_marked(PISTOL));

    /* Both kinds: by distance, without swapping at every step. */
    scene(); equip(SWORD); equip(PISTOL); assert(think(GUARD,0)==PISTOL);
    o[ENEMY].x=7; assert(think(GUARD,ENEMY)==PISTOL);
    o[ENEMY].x=2; assert(think(GUARD,ENEMY)==PISTOL);
    o[ENEMY].x=1; assert(think(GUARD,ENEMY)==SWORD);
    o[ENEMY].x=3; assert(think(GUARD,ENEMY)==SWORD);
    o[ENEMY].x=5; assert(think(GUARD,ENEMY)==PISTOL);
    /* A repeating attack stops for the swap, without stalling when it fails. Expert AI swaps by itself. */
    o[ENEMY].x=1; expert_allies=1; assert(!modern_weapon_choice_interrupts(GUARD,ENEMY)); expert_allies=0;
    assert(modern_weapon_choice_interrupts(GUARD,ENEMY) && !modern_weapon_choice_interrupts(GUARD,ENEMY));
    ticks+=3000; assert(modern_weapon_choice_interrupts(GUARD,ENEMY));
    ticks+=3000; turn_based=true; assert(!modern_weapon_choice_interrupts(GUARD,ENEMY)); turn_based=false;
    /* The player decides for the companion under direct control. */
    o[ENEMY].x=1; selected=GUARD; put(RING,GUARD,0); assert(think(GUARD,ENEMY)==PISTOL);
    selected=0; turn_based=manual_turn=true; put(KNIFE,GUARD,0); assert(think(GUARD,ENEMY)==PISTOL);
    manual_turn=false; assert(think(GUARD,ENEMY)==SWORD);

    /* Out of ammunition, broken or no longer mastered: the other choice, then the original selection, then back. */
    o[ENEMY].x=7; ammo_left=0; assert(think(GUARD,ENEMY)==SWORD);
    o[SWORD].broken=true; put(SHIELD,GUARD,0); assert(think(GUARD,ENEMY)==AXE);
    ammo_left=10; assert(think(GUARD,ENEMY)==PISTOL);
    o[PISTOL].untrained=true; o[SWORD].broken=false; assert(think(GUARD,ENEMY)==SWORD);

    /* One kind chosen: it stays in hand. Another weapon only when no way leads to the enemy. */
    scene(); equip(SWORD); o[ENEMY].x=7; assert(think(GUARD,ENEMY)==SWORD);
    ticks+=3000; path_result=0; path_done=false; assert(think(GUARD,ENEMY)==SWORD);
    ticks+=3000; path_done=true; path_calls=0; assert(think(GUARD,ENEMY)==RIFLE && think(GUARD,ENEMY)==RIFLE && path_calls==1);
    expert_plan(GUARD,ENEMY); assert(offers(RIFLE) && offers(PISTOL) && offers(SWORD) && !offers(AXE));
    ticks+=3000; path_result=4; assert(think(GUARD,ENEMY)==SWORD);
    o[ENEMY].x=1; assert(think(GUARD,ENEMY)==SWORD);
    scene(); equip(PISTOL); assert(think(GUARD,ENEMY)==PISTOL); o[ENEMY].x=11; assert(think(GUARD,ENEMY)==PISTOL);

    /* A two-handed choice puts the shield away. */
    scene(); put(GREATSWORD,GUARD,0); equip(GREATSWORD); assert(item_wield_set(SWORD,ITEM_INV_LOC_WEAPON));
    put(SHIELD,GUARD,ITEM_INV_LOC_SHIELD); assert(think(GUARD,ENEMY)==GREATSWORD && !item_wield_get(GUARD,ITEM_INV_LOC_SHIELD));
    item_wield_set(SWORD,ITEM_INV_LOC_WEAPON); take(SHIELD); put(SHIELD,GUARD,ITEM_INV_LOC_SHIELD); o[SHIELD].stuck=true;
    assert(think(GUARD,ENEMY)==AXE);
    /* A weapon that cannot be taken off is left alone. */
    o[SHIELD].stuck=false; o[AXE].stuck=true; assert(!modern_weapon_choice_pending(GUARD,ENEMY) && think(GUARD,ENEMY)==AXE);

    /* Expert AI plans with the chosen weapons, a quest weapon included, and falls back to the rest. */
    scene(); equip(SWORD); expert_plan(GUARD,ENEMY); assert(planned==1 && offers(SWORD));
    equip(PISTOL); expert_plan(GUARD,ENEMY); assert(planned==2 && offers(SWORD) && offers(PISTOL));
    assert(expert_ready(GUARD,SWORD) && item_wield_get(GUARD,ITEM_INV_LOC_WEAPON)==SWORD);
    ammo_left=0; o[SWORD].broken=true; put(KNIFE,GUARD,0); expert_plan(GUARD,ENEMY); assert(offers(KNIFE) && !offers(PISTOL) && !offers(AXE));
    scene(); assert(!expert_ready(GUARD,AXE)); equip(AXE); item_wield_set(SWORD,ITEM_INV_LOC_WEAPON);
    expert_plan(GUARD,ENEMY); assert(planned==1 && offers(AXE) && expert_ready(GUARD,AXE));

    /* The ways a choice ends. */
    scene(); equip(SWORD); unequip(GUARD); assert(!modern_weapon_choice_any(GUARD) && think(GUARD,ENEMY)==AXE);
    scene(); equip(SWORD); modern_weapon_choice_clear(SWORD); assert(!modern_weapon_choice_marked(SWORD) && think(GUARD,ENEMY)==AXE);
    scene(); equip(SWORD); equip(PISTOL); modern_weapon_choice_clear(SWORD); assert(!modern_weapon_choice_marked(SWORD) && modern_weapon_choice_marked(PISTOL));
    scene(); equip(SWORD); take(SWORD); put(SWORD,CHEST,0); take(SWORD); put(SWORD,GUARD,0); assert(!modern_weapon_choice_any(GUARD));
    scene(); equip(SWORD); drop(SWORD); put(SWORD,GUARD,0); assert(!modern_weapon_choice_any(GUARD) && think(GUARD,ENEMY)==AXE);
    scene(); equip(SWORD); take(SWORD); o[SWORD].gone=true; assert(think(GUARD,ENEMY)==AXE && modern_weapon_choice_save() && !modern_weapon_choice_any(GUARD) && !save_file());

    /* Dragging it out of the window and back is no change; landing in the bag ends it. */
    for(int bag=0;bag<2;bag++) {
        scene(); equip(SWORD); equip(PISTOL);
        modern_weapon_choice_input_begin(HERO,GUARD); take(PISTOL); modern_weapon_choice_input_end(0);
        assert(!modern_weapon_choice_marked(PISTOL));
        modern_weapon_choice_input_begin(HERO,GUARD); modern_weapon_choice_input_end(0);
        modern_weapon_choice_input_begin(HERO,GUARD); put(PISTOL,GUARD,bag?0:ITEM_INV_LOC_WEAPON); modern_weapon_choice_input_end(0);
        assert(modern_weapon_choice_marked(PISTOL)==!bag && modern_weapon_choice_marked(SWORD));
    }

    /* The AI may ready the weapon on the cursor. Dropping it in the bag then takes nothing off. */
    scene(); equip(SWORD); ammo_left=0;
    modern_weapon_choice_input_begin(HERO,GUARD); assert(item_wield_set(PISTOL,ITEM_INV_LOC_WEAPON)); modern_weapon_choice_input_end(SWORD);
    assert(think(GUARD,0)==SWORD);
    modern_weapon_choice_input_begin(HERO,GUARD); modern_weapon_choice_input_end(SWORD);
    modern_weapon_choice_input_begin(HERO,GUARD); sub_464C50(GUARD,ITEM_INV_LOC_WEAPON); modern_weapon_choice_input_end(0);
    assert(modern_weapon_choice_marked(SWORD) && modern_weapon_choice_marked(PISTOL) && think(GUARD,0)==SWORD);
    /* Dropping it on the hand is a choice all the same. */
    scene(); modern_weapon_choice_input_begin(HERO,GUARD); modern_weapon_choice_input_end(AXE); assert(think(GUARD,ENEMY)==AXE);
    modern_weapon_choice_input_begin(HERO,GUARD); modern_weapon_choice_input_end(0); assert(modern_weapon_choice_marked(AXE));
    /* A weapon the player drags out of the hand is taken off. */
    modern_weapon_choice_input_begin(HERO,GUARD); modern_weapon_choice_input_end(AXE);
    modern_weapon_choice_input_begin(HERO,GUARD); sub_464C50(GUARD,ITEM_INV_LOC_WEAPON); modern_weapon_choice_input_end(0);
    assert(!modern_weapon_choice_any(GUARD));

    /* Leaving the party suspends a choice. Others never have one. */
    scene(); equip(SWORD); o[GUARD].f[OBJ_F_SCRIPTS_IDX]=0; put(RING,GUARD,0); assert(!modern_weapon_choice_marked(SWORD) && think(GUARD,ENEMY)==AXE);
    o[GUARD].f[OBJ_F_SCRIPTS_IDX]=HERO; put(KNIFE,GUARD,0); assert(think(GUARD,ENEMY)==SWORD);
    o[GUARD].f[OBJ_F_SPELL_FLAGS]=OSF_MIND_CONTROLLED; put(SHIELD,GUARD,0); assert(think(GUARD,ENEMY)==AXE);
    scene(); take(SWORD); put(SWORD,WOLF,0); equip(SWORD); assert(!modern_weapon_choice_any(WOLF));
    take(SWORD); put(SWORD,HERO,0); equip(SWORD); assert(!modern_weapon_choice_marked(SWORD));
    scene(); network=true; equip(SWORD); assert(!modern_weapon_choice_any(GUARD));

    /* Save and load, including a companion left on another map. */
    scene(); equip(SWORD); equip(PISTOL); assert(modern_weapon_choice_save() && save_file());
    modern_weapon_choice_reset(); assert(!modern_weapon_choice_marked(SWORD)); modern_weapon_choice_load();
    assert(modern_weapon_choice_marked(SWORD) && modern_weapon_choice_marked(PISTOL) && think(GUARD,ENEMY)==SWORD && !*events);
    for(int i=0;i<OBJECTS;i++) o[i].unloaded=i==GUARD || i>=SWORD;
    assert(modern_weapon_choice_save()); modern_weapon_choice_load();
    for(int i=0;i<OBJECTS;i++) o[i].unloaded=false;
    assert(modern_weapon_choice_marked(SWORD) && modern_weapon_choice_marked(PISTOL));

    /* A damaged file costs the choices, never the save. */
    FILE* f=fopen(local(CHOICE_FILE),"ab"); fputc(0,f); fclose(f);
    modern_weapon_choice_load(); assert(!modern_weapon_choice_any(GUARD) && strstr(events,"load_ignored"));
    uint32_t bad[]={CHOICE_MAGIC,1,5000}; f=fopen(local(CHOICE_FILE),"wb"); fwrite(bad,sizeof bad,1,f); fclose(f);
    modern_weapon_choice_load(); assert(!modern_weapon_choice_any(GUARD));
    /* Without choices the save is the same as before. An old one simply has none. */
    assert(modern_weapon_choice_save() && !save_file());
    scene(); equip(SWORD); *events=0; assert(modern_weapon_choice_any(GUARD)); modern_weapon_choice_load(); assert(!modern_weapon_choice_any(GUARD) && !*events && think(GUARD,ENEMY)==AXE);
    puts("companion weapon choice: ok");
    return 0;
}
'''
for name, code in (("@PLANNER@", planner), ("@PLANNER_CHOICE@", planner_choice),
                   ("@PLANNER_READY@", planner_ready), ("@SWAP_CHECK@", swap_check)):
    checks = checks.replace(name, code)

with tempfile.TemporaryDirectory() as tmp:
    source, binary, saves = Path(tmp, "choice.c"), Path(tmp, "choice"), Path(tmp, "saves")
    saves.mkdir()
    source.write_text(fixture + header + inventory_code + module + wield_best + checks, encoding="utf-8")
    subprocess.run([*shlex.split(os.environ.get("CC", "cc")), "-std=gnu11", "-Wall", "-Werror", "-Wno-unused",
                    str(source), "-o", str(binary)], check=True)
    subprocess.run([str(binary), str(saves)], check=True)
