#!/usr/bin/env python3
"""The shortcut that repeats the last spell or skill: tracking, loads and companions."""
import os
import re
import shlex
import subprocess
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
ui = root / "source/src/ui"
native = (ui / "hotkey_ui.c").read_text(encoding="utf-8")
combat = (ui / "modern_combat.inc").read_text(encoding="utf-8")
panels = (ui / "modern_panels.inc").read_text(encoding="utf-8")


def function(text, signature):
    start = text.index("\n" + signature + "\n{") + 1
    return text[start:text.index("\n}", start) + 2] + "\n"


def branch(text, start):
    """One line of an action handler."""
    begin = text.index(start)
    return text[begin:text.index("\n", begin)] + "\n"


college = panels[panels.index("    if(action>=870 && action<875 && p==5) {"):]
college = college[:college.index("\n    }") + 6] + "\n"
tracker = "".join(function(native, name) for name in (
    "void sub_57E5A0(Hotkey* hotkey)", "void hotkey_ui_reset_recent_actions(void)",
    "void sub_57EFA0(int type, int data, int64_t item_obj)",
    "bool hotkey_ui_save(TigFile* stream)", "bool hotkey_ui_load(GameLoadInfo* load_info)",
    "void modern_last_action_record(int64_t actor, int type, int data)",
    "bool modern_last_action_available(void)", "bool modern_last_action_repeat(void)"))

# A controller repeats it from the quick slot wheel, which shows X only when there is something to repeat.
pad = (ui / "modern_gamepad_ui.inc").read_text(encoding="utf-8")
wheel = (ui / "modern_gamepad_wheel.inc").read_text(encoding="utf-8")
choice = pad[pad.index("if(!pad_menu_radial && (pressed&PAD_BUTTON(SDL_GAMEPAD_BUTTON_WEST)) && modern_last_action_available()) {"):]
assert "pad_radial=false;pending_action=952;" in choice[:choice.index("return;")]
assert pad.index("if(!pad_menu_radial && (pressed") < pad.index("if(released&PAD_BUTTON(pad_menu_radial?")
assert "bool repeat=!menus && !pad_binding.type && modern_last_action_available();" in wheel
selector = function(combat, "static bool selector_spell_ap(int64_t actor)") \
    + function(combat, "static bool selector_spell_action(int action)")

code = r'''
#include <assert.h>
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define OBJ_HANDLE_NULL 0
#define TIG_ART_ID_INVALID 0
#define TIG_BUTTON_HANDLE_INVALID -1
#define SPELL_COUNT 80
enum {HOTKEY_NONE,HOTKEY_ITEM,HOTKEY_SKILL,HOTKEY_SPELL,HOTKEY_ITEM_SPELL};
enum {OID_TYPE_NULL};
typedef unsigned int tig_art_id_t;
typedef int tig_button_handle_t;
typedef struct {int64_t obj;struct {struct {int type;} objid;} field_8;} Ref;
typedef struct {int art_num,button_handle;} UiButtonInfo;
typedef struct {int slot,type,data,count,flags;tig_art_id_t art_id;Ref item_obj;UiButtonInfo info;} Hotkey;
typedef struct {int used,at;int values[64];} TigFile;
typedef struct {TigFile* stream;} GameLoadInfo;
typedef struct {int spell;int64_t item,actor;} SelectorSpell;
static Hotkey stru_683518[2],stru_6835E0[10];
static UiButtonInfo natives[2]={{0,7},{0,8}};
static int companion_hotkey_count,hotkey_ui_dragging_index;
static bool hotkey_ui_dragging;

static int selector,tactical_spell_page,selector_spell_pages=1,selector_spell_count;
static int tactical_maintained_count,tactical_maintained_ids[32],selector_college;
static SelectorSpell selector_spells[10];
/* 1 is the hero, 2 a companion, 0 an enemy turn. */
static int64_t actor=1,cast_by,cast_spell,skill_by,used_skill,activated;
static bool turn_based,ready=true,typing,menu;
static int points=10,fatigue=50,sounds;

static int sub_557B50(int index){return index?0:1;}
static int sub_579F70(int skill){return 200+skill;}
static int spell_icon(int spell){return 300+spell;}
static UiButtonInfo* intgame_recent_action_button_get(int i){return &natives[i];}
static int tig_art_interface_id_create(int n,int a,int b,int c,tig_art_id_t* id){assert(!a&&!b&&!c);*id=n;return 0;}
static int tig_art_num_get(tig_art_id_t id){return id;}
static void tig_button_set_art(int handle,tig_art_id_t id){assert(handle==7||handle==8);(void)id;}
static void sub_4440E0(int64_t obj,Ref* ref){ref->obj=obj;}
static bool intgame_save_hotkey(Hotkey* h,TigFile* f){f->values[f->used++]=h->type;f->values[f->used++]=h->data;return true;}
static bool intgame_load_hotkey(Hotkey* h,TigFile* f){
    if(f->at>=f->used)return false;
    h->type=f->values[f->at++];h->data=f->values[f->at++];sub_4440E0(0,&h->item_obj);return true;
}
static bool companion_hotkeys_save(void){return true;}
static bool companion_hotkeys_load(void){return true;}
static bool player_is_local_pc_obj(int64_t obj){return obj==1;}
static int64_t combat_input_actor(void){return actor;}
static bool combat_input_ready(int64_t obj){return obj==actor && ready;}
static bool combat_turn_based_is_active(void){return turn_based;}
static int combat_action_points_get(void){return points;}
static int critter_fatigue_current(int64_t obj){assert(obj==1||obj==2);return fatigue;}
static bool textedit_ui_is_focused(void){return typing;}
static bool mainmenu_ui_is_active(void){return menu;}
static void gsound_play_sfx(int id,int loops){assert(!id&&loops==1);sounds++;}
static bool spell_is_known(int64_t obj,int spell){(void)obj;return spell<20;}
static bool modern_spell_resources(int64_t obj,int spell,int* cost){
    *cost=0;if(!spell_is_known(obj,spell))return false;
    *cost=5+spell;return fatigue>=*cost;
}
static void intgame_hotkey_activate(Hotkey* h){if(!turn_based||combat_input_ready(actor))activated=actor*1000+h->type*100+h->data;}
static void spell_ui_activate(int64_t obj,int spell){cast_by=obj;cast_spell=spell;}
static void sub_579FA0(int64_t obj,int skill){skill_by=obj;used_skill=skill;}
static void modern_spell_stop(int64_t obj,int id){(void)obj;(void)id;}
static bool selector_item_spell_valid(int64_t a,int64_t item,int spell){(void)a;(void)item;(void)spell;return true;}
static void modern_item_spell_activate(int64_t a,int64_t item,int spell){(void)item;cast_by=a;cast_spell=spell;}
''' + tracker + selector + r'''
static bool panel_action(int action)
{
    int p=5;
''' + college + branch(panels, "    if(action>=880 && action<884 && p==5)") + "    return false;\n}\n" + r'''
static void expect(int first_type,int first,int second_type,int second)
{
    assert(stru_683518[0].type==first_type && stru_683518[0].data==first);
    assert(stru_683518[1].type==second_type && stru_683518[1].data==second);
}
static void tracking(void)
{
    /* A new game starts like the original: pickpocket, then stealth. */
    hotkey_ui_reset_recent_actions();expect(HOTKEY_SKILL,1,HOTKEY_SKILL,0);
    /* Both spell menus and the skill menu feed the pair, for the hero only. */
    selector=1;assert(selector_spell_action(1403) && cast_by==1 && cast_spell==3);
    expect(HOTKEY_SPELL,3,HOTKEY_SKILL,1);
    selector=1;assert(selector_spell_action(1403));expect(HOTKEY_SPELL,3,HOTKEY_SKILL,1);
    selector_college=1;assert(panel_action(872) && cast_spell==7);expect(HOTKEY_SPELL,7,HOTKEY_SPELL,3);
    assert(panel_action(882) && used_skill==2);expect(HOTKEY_SKILL,2,HOTKEY_SPELL,7);
    actor=2;
    assert(panel_action(880) && skill_by==2);
    selector=1;assert(selector_spell_action(1404) && cast_by==2);
    expect(HOTKEY_SKILL,2,HOTKEY_SPELL,7);
    actor=1;
    /* Item spells are not recorded: losing the item would break the save. */
    selector_spell_count=1;selector_spells[0]=(SelectorSpell){9,42,1};
    selector=1;assert(selector_spell_action(1540) && cast_spell==9);expect(HOTKEY_SKILL,2,HOTKEY_SPELL,7);
    /* A spell the hero cannot pay for was not used. */
    fatigue=1;selector=1;selector_spell_action(1403);expect(HOTKEY_SKILL,2,HOTKEY_SPELL,7);fatigue=50;
}
static void loading(void)
{
    TigFile file={0};
    assert(hotkey_ui_save(&file) && file.used==24);
    for(int i=0;i<2;i++) {
        file.at=0;
        hotkey_ui_reset_recent_actions();
        assert(hotkey_ui_load(&(GameLoadInfo){&file}));
        expect(HOTKEY_SKILL,2,HOTKEY_SPELL,7);
        /* Loading over another game leaves nothing of it. */
        sub_57EFA0(HOTKEY_SPELL,11,0);sub_57EFA0(HOTKEY_SPELL,12,0);
        file.at=0;assert(hotkey_ui_load(&(GameLoadInfo){&file}));
        expect(HOTKEY_SKILL,2,HOTKEY_SPELL,7);
    }
    file.at=0;file.used=0;assert(!hotkey_ui_load(&(GameLoadInfo){&file}));
}
static void activation(void)
{
    hotkey_ui_reset_recent_actions();sub_57EFA0(HOTKEY_SPELL,7,0);sub_57EFA0(HOTKEY_SPELL,3,0);
    for(int mode=0;mode<2;mode++) {
        turn_based=mode;activated=sounds=0;
        assert(modern_last_action_available() && modern_last_action_repeat() && activated==1303 && sounds==1);
        expect(HOTKEY_SPELL,3,HOTKEY_SPELL,7);
        /* Never with a companion, during an enemy turn or while writing. */
        activated=0;
        actor=2;assert(!modern_last_action_available() && !modern_last_action_repeat());
        actor=0;assert(!modern_last_action_repeat());actor=1;
        typing=true;assert(!modern_last_action_repeat());typing=false;
        menu=true;assert(!modern_last_action_repeat());menu=false;
        assert(!activated);
        /* An empty or damaged entry repeats nothing. */
        Hotkey kept=stru_683518[0];
        stru_683518[0]=(Hotkey){0};assert(!modern_last_action_repeat());
        stru_683518[0]=(Hotkey){.type=HOTKEY_SPELL,.data=SPELL_COUNT};assert(!modern_last_action_repeat() && !activated);
        stru_683518[0]=kept;
    }
    turn_based=false;
}
int main(void)
{
    tracking();loading();activation();
    puts("PASS: last action, loads and hero ownership");
}
'''

with tempfile.TemporaryDirectory(prefix="arcanum-last-action-") as directory:
    path = Path(directory)
    (path / "recent.c").write_text(code, encoding="utf-8")
    cc = shlex.split(os.environ.get("CC", "cc"))
    subprocess.run([*cc, "-std=gnu17", "-Wall", "-Wextra", "-Werror", str(path / "recent.c"), "-o", str(path / "recent"), "-lm"], check=True)
    subprocess.run([str(path / "recent")], check=True)
