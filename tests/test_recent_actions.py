#!/usr/bin/env python3
"""The two recent-action buttons: tracking, loads, companions, costs and layout."""
import os
import re
import shlex
import subprocess
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
ui = root / "source/src/ui"
native = (ui / "hotkey_ui.c").read_text(encoding="utf-8")
bar = (ui / "modern_bottom_bar.inc").read_text(encoding="utf-8")
combat = (ui / "modern_combat.inc").read_text(encoding="utf-8")
panels = (ui / "modern_panels.inc").read_text(encoding="utf-8")
recent = (ui / "modern_recent_actions.inc").read_text(encoding="utf-8")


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
    "static bool recent_action_has_slot(int type, int data)",
    "void modern_recent_action_record(int64_t actor, int type, int data)",
    "Hotkey* modern_recent_action_get(int index)", "bool modern_recent_action_activate(int index)"))
selector = function(combat, "static bool selector_spell_ap(int64_t actor)") \
    + function(combat, "static bool selector_spell_action(int action)")
geometry = bar[bar.index("#define BOTTOM_BAR_WIDTH"):bar.index("\nstatic void bottom_bar_load(")] \
    + function(bar, "static SDL_FRect bottom_bar_rect(float x,float y,float w,float h)")

# Every other control of the bar, in the coordinates of its picture.
controls = re.findall(r"top_bar_native_button\(bottom_bar_rect\((\d+),(\d+),(\d+),(\d+)\)", bar)
assert len(controls) == 6 and "draw_recent_actions(available);" in bar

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
#define MAX_BUTTONS 256
#define RECENT_ACTION 952
enum {HOTKEY_NONE,HOTKEY_ITEM,HOTKEY_SKILL,HOTKEY_SPELL,HOTKEY_ITEM_SPELL};
enum {KB_LAST,TC_AP,OID_TYPE_NULL};
typedef unsigned int tig_art_id_t;
typedef int tig_button_handle_t;
typedef struct {int64_t obj;struct {struct {int type;} objid;} field_8;} Ref;
typedef struct {int art_num,button_handle;} UiButtonInfo;
typedef struct {int slot,type,data,count,flags;tig_art_id_t art_id;Ref item_obj;UiButtonInfo info;} Hotkey;
typedef struct {int used,at;int values[64];} TigFile;
typedef struct {TigFile* stream;} GameLoadInfo;
typedef struct {float x,y,w,h;} SDL_FRect;
typedef struct {unsigned char r,g,b,a;} SDL_Color;
typedef struct {SDL_FRect rect;int action;bool enabled;} Button;
typedef struct {int spell;int64_t item,actor;} SelectorSpell;
static Hotkey stru_683518[2],stru_6835E0[10];
static UiButtonInfo natives[2]={{0,7},{0,8}};
static int companion_hotkey_count,hotkey_ui_dragging_index;
static bool hotkey_ui_dragging;
static Button buttons[MAX_BUTTONS];
static int button_count,selector,tactical_spell_page,selector_spell_pages=1,selector_spell_count;
static int tactical_maintained_count,tactical_maintained_ids[32],selector_college;
static SelectorSpell selector_spells[10];
static float canvas_w,canvas_h;
/* 1 is the hero, 2 a companion, 0 an enemy turn. */
static int64_t actor=1,cast_by,cast_spell,skill_by,used_skill,activated;
static bool turn_based,ready=true,typing,menu;
static int points=10,fatigue=50,sounds,painted,dimmed;

/* The last quick slot of the second bank. */
enum {COMPANION_HOTKEY_SLOTS=20};
typedef struct { Hotkey slots[COMPANION_HOTKEY_SLOTS]; } CompanionHotkeys;
static CompanionHotkeys hero_bank;static Hotkey native_slots[10];static bool no_bank;
#define quick hero_bank.slots[19]
/* Always the hero's bank, even while a companion is selected. */
static CompanionHotkeys* companion_hotkey_bank(int64_t obj,bool create){assert(obj==1&&!create);return no_bank?NULL:&hero_bank;}
static Hotkey* sub_57F240(int i){assert(i>=0&&i<10);return &native_slots[i];}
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
static int64_t player_get_local_pc_obj(void){return 1;}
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
static const char* tr(const char* fr,const char* en){(void)fr;return en;}
static const char* game_text(const char* s){return s;}
static const char* spell_name(int n){return n==3?"Harm":"Heal";}
static const char* sub_57A700(int n){return n?"Pickpocket":"Prowl";}
static const char* actor_name(int64_t obj){assert(obj==1);return "Hero";}
static const char* key_name(int n){assert(n==KB_LAST);return "Shift + A";}
static const char* tactical_text(int n){assert(n==TC_AP);return "AP";}
static const char* modern_intgame_text(int n){assert(n==44);return "Fatigue";}
static size_t SDL_strlcat(char* d,const char* s,size_t n){size_t k=strlen(d);if(k<n)snprintf(d+k,n-k,"%s",s);return k;}
static void fill(SDL_FRect r,SDL_Color c){assert(r.w>0);if(c.a<255)dimmed++;}
static void outline(SDL_FRect r,SDL_Color c){(void)r;(void)c;}
static void draw_quickslot_item(Hotkey* h,SDL_FRect r){assert(h->art_id&&r.w>0);painted++;}
static void top_bar_control(SDL_FRect r,int action,bool available){buttons[button_count++]=(Button){r,action,available};}
''' + tracker + geometry + selector + r'''
static bool panel_action(int action)
{
    int p=5;
''' + college + branch(panels, "    if(action>=880 && action<884 && p==5)") + "    return false;\n}\n" + recent + r'''
static void expect(int first_type,int first,int second_type,int second)
{
    assert(stru_683518[0].type==first_type && stru_683518[0].data==first);
    assert(stru_683518[1].type==second_type && stru_683518[1].data==second);
}
static void draw(bool available,bool first,bool second,int icons,int dim)
{
    button_count=painted=dimmed=0;
    draw_recent_actions(available);
    assert(button_count==2 && buttons[0].action==952 && buttons[1].action==953);
    assert(buttons[0].enabled==first && buttons[1].enabled==second && painted==icons && dimmed==dim);
}
static void hint(int action,const char* text)
{
    char label[256];
    assert(recent_action_hint(action,label,sizeof(label)));
    if(strcmp(label,text)){printf("\"%s\"\n",label);assert(false);}
}
static bool overlap(SDL_FRect a,SDL_FRect b)
{
    return a.x<b.x+b.w && b.x<a.x+a.w && a.y<b.y+b.h && b.y<a.y+a.h;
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
    /* What already has a quick slot works, but does not repeat the bar here. */
    quick=(Hotkey){.type=HOTKEY_SPELL,.data=3};
    selector=1;assert(selector_spell_action(1403) && cast_spell==3);expect(HOTKEY_SKILL,2,HOTKEY_SPELL,7);
    quick=(Hotkey){.type=HOTKEY_SKILL,.data=0};
    assert(panel_action(880) && used_skill==0);expect(HOTKEY_SKILL,2,HOTKEY_SPELL,7);
    /* A slot holding an item, or another kind with the same number, changes nothing. */
    quick=(Hotkey){.type=HOTKEY_ITEM_SPELL,.data=7};
    selector_college=1;panel_action(872);expect(HOTKEY_SPELL,7,HOTKEY_SKILL,2);
    quick=(Hotkey){0};panel_action(882);expect(HOTKEY_SKILL,2,HOTKEY_SPELL,7);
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
        assert(modern_recent_action_activate(0) && activated==1303);
        assert(modern_recent_action_activate(1) && activated==1307 && sounds==2);
        expect(HOTKEY_SPELL,3,HOTKEY_SPELL,7);
        /* Never with a companion, during an enemy turn or while writing. */
        activated=0;
        actor=2;assert(!modern_recent_action_activate(0) && !modern_recent_action_activate(1));
        actor=0;assert(!modern_recent_action_activate(0));actor=1;
        typing=true;assert(!modern_recent_action_activate(0));typing=false;
        menu=true;assert(!modern_recent_action_activate(0));menu=false;
        assert(!modern_recent_action_activate(-1) && !modern_recent_action_activate(2) && !activated);
    }
    turn_based=false;
}
static Hotkey* got(int index,int type,int data)
{
    Hotkey* hk=modern_recent_action_get(index);
    assert(hk?hk->type==type && hk->data==data:type==0);
    return hk;
}
/* A quick slot given after the use hides the button, and the other moves up. */
static void slotted(void)
{
    hotkey_ui_reset_recent_actions();sub_57EFA0(HOTKEY_SPELL,7,0);sub_57EFA0(HOTKEY_SKILL,2,0);
    Hotkey* places[]={&quick,&hero_bank.slots[4],&native_slots[4]};
    for(int i=0;i<3;i++)for(int selected=1;selected<3;selected++) {
        no_bank=i==2;actor=selected;
        *places[i]=(Hotkey){.type=HOTKEY_SKILL,.data=2};got(0,HOTKEY_SPELL,7);got(1,0,0);
        activated=0;assert(modern_recent_action_activate(0)==(selected==1));
        if(selected==1)assert(activated==1307);
        assert(!modern_recent_action_activate(1));
        *places[i]=(Hotkey){.type=HOTKEY_SPELL,.data=7};got(0,HOTKEY_SKILL,2);got(1,0,0);
        /* Nothing is lost: the buttons return when the slot is emptied. */
        *places[i]=(Hotkey){0};got(0,HOTKEY_SKILL,2);got(1,HOTKEY_SPELL,7);
    }
    no_bank=false;actor=1;
    quick=(Hotkey){.type=HOTKEY_SPELL,.data=7};native_slots[0]=(Hotkey){.type=HOTKEY_SKILL,.data=2};got(0,0,0);got(1,0,0);
    /* An item in the hero's slot covers the original one behind it. */
    hero_bank.slots[0]=(Hotkey){.type=HOTKEY_ITEM_SPELL,.data=2};got(0,HOTKEY_SKILL,2);got(1,0,0);
    memset(&hero_bank,0,sizeof(hero_bank));memset(native_slots,0,sizeof(native_slots));
}
static void display(void)
{
    canvas_w=1600;canvas_h=900;
    draw(true,true,true,2,0);
    draw(false,false,false,2,2);
    hint(952,"Harm [Shift + A]  ·  Fatigue 8");hint(953,"Heal  ·  Fatigue 12");
    actor=2;draw(true,false,false,2,2);hint(952,"Hero : Harm [Shift + A]  ·  Fatigue 8");actor=1;
    turn_based=true;
    draw(true,true,true,2,0);hint(953,"Heal  ·  4 AP  ·  Fatigue 12");
    actor=0;draw(false,false,false,2,2);hint(953,"Heal  ·  4 AP  ·  Fatigue 12");actor=1;
    points=0;draw(true,false,false,2,2);hint(953,"Heal  ·  4 AP  ·  Fatigue 12  ·  Insufficient AP");points=10;
    turn_based=false;fatigue=10;
    draw(true,true,false,2,1);hint(953,"Heal  ·  Fatigue 12  ·  Insufficient fatigue");fatigue=50;
    /* A forgotten spell, then a cleared entry. */
    sub_57EFA0(HOTKEY_SPELL,30,0);draw(true,false,true,2,1);
    sub_57E5A0(&stru_683518[0]);draw(true,true,false,1,0);hint(952,"Harm [Shift + A]  ·  Fatigue 8");hint(953,"");
    assert(!modern_recent_action_activate(1));
    char label[8];assert(!recent_action_hint(951,label,sizeof(label)) && !recent_action_hint(954,label,sizeof(label)));
}
static void layout(void)
{
    const float controls[][4]={''' + ",".join("{%s}" % ",".join(c) for c in controls) + r'''};
    /* 1280x720, 800x600, 1920x1080 and a narrow window. */
    const float widths[]={1600,1200,1600,900};
    for(int size=0;size<4;size++) {
        canvas_w=widths[size];canvas_h=900;
        draw(true,true,true,2,0);
        SDL_FRect first=buttons[0].rect,second=buttons[1].rect;
        SDL_FRect center=bottom_bar_rect(536,0,1035,436),gauge=bottom_bar_rect(1928,0,152,436),all=bottom_bar_rect(0,0,2080,436);
        assert(!overlap(first,second) && first.y>=all.y && second.y+second.h<=all.y+all.h);
        for(int i=0;i<2;i++) {
            SDL_FRect r=buttons[i].rect;
            assert(!overlap(r,center) && !overlap(r,gauge) && r.w>24);
            for(size_t j=0;j<sizeof(controls)/sizeof(*controls);j++)
                assert(!overlap(r,bottom_bar_rect(controls[j][0],controls[j][1],controls[j][2],controls[j][3])));
        }
        /* One place in every state. */
        turn_based=true;draw(true,true,true,2,0);turn_based=false;
        assert(!memcmp(&first,&buttons[0].rect,sizeof(first)) && !memcmp(&second,&buttons[1].rect,sizeof(second)));
    }
}
int main(void)
{
    tracking();loading();activation();display();
    hotkey_ui_reset_recent_actions();sub_57EFA0(HOTKEY_SPELL,3,0);
    canvas_h=900;
    layout();
    slotted();
    puts("PASS: recent actions, loads, hero ownership, costs and fixed layout");
}
'''

with tempfile.TemporaryDirectory(prefix="arcanum-recent-") as directory:
    path = Path(directory)
    (path / "recent.c").write_text(code, encoding="utf-8")
    cc = shlex.split(os.environ.get("CC", "cc"))
    subprocess.run([*cc, "-std=gnu17", "-Wall", "-Wextra", "-Werror", str(path / "recent.c"), "-o", str(path / "recent"), "-lm"], check=True)
    subprocess.run([str(path / "recent")], check=True)
