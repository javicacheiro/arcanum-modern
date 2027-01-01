#!/usr/bin/env python3
"""Exercise persisted bindings and character-separated notes using production C."""
from pathlib import Path
import os, shlex, subprocess, tempfile
root=Path(__file__).resolve().parents[1]/'source/src/ui'
keys=(root/'modern_keys.inc').read_text()
notes=(root/'modern_notebook.inc').read_text()
def function(source,name):
    start=source.index('static ',source.rfind('\n',0,source.index(name+'('))+1)
    end=source.index('\n}',source.index('{',start))+2
    return source[start:end]
prelude=r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
#include <errno.h>
#include <sys/stat.h>
#define OID_STR_LEN 100
enum {SDL_BUTTON_MIDDLE=2,SDL_BUTTON_X1=4,SDL_BUTTON_X2=5};
typedef uint64_t Uint64;
typedef struct ModernMap { int mode,map,townmap; } ModernMap;
static Uint64 SDL_GetTicks(void){return 0;}
#define SDL_isalnum(c) isalnum((unsigned char)(c))
static void SDL_strlcpy(char* dst,const char* src,size_t size){snprintf(dst,size,"%s",src);}
static const char* tr(const char* fr,const char* en){(void)en;return fr;}
static const char* key_label(int i){(void)i;return "Other action";}
static bool SDL_RenamePath(const char* a,const char* b){return rename(a,b)==0;}
static bool dirty;
static int64_t pc=1;
static int64_t player_get_local_pc_obj(void){return pc;}
static bool obj_handle_is_valid(int64_t o){return o>0;}
static int64_t obj_get_id(int64_t o){return o;}
static void objid_id_to_str(char* s,int64_t id){sprintf(s,"PC:%ld",(long)id);}
'''
prelude+='enum {'+','.join('SDL_SCANCODE_'+chr(65+i)+'='+str(i+4) for i in range(26))+',SDL_SCANCODE_SPACE=44,SDL_SCANCODE_LEFTBRACKET=47,SDL_SCANCODE_RIGHTBRACKET=48,SDL_SCANCODE_RIGHT=79,SDL_SCANCODE_LEFT=80,SDL_SCANCODE_DOWN=81,SDL_SCANCODE_UP=82,SDL_SCANCODE_TAB=43,SDL_SCANCODE_COMMA=54,SDL_SCANCODE_PERIOD=55,SDL_SCANCODE_SLASH=56,SDL_SCANCODE_1=30,SDL_SCANCODE_2,SDL_SCANCODE_3,SDL_SCANCODE_4,SDL_SCANCODE_5,SDL_SCANCODE_6,SDL_SCANCODE_7,SDL_SCANCODE_8,SDL_SCANCODE_9,SDL_SCANCODE_0,SDL_SCANCODE_F1=58,SDL_SCANCODE_F2,SDL_SCANCODE_F3,SDL_SCANCODE_F4,SDL_SCANCODE_F5,SDL_SCANCODE_F6,SDL_SCANCODE_F7,SDL_SCANCODE_F8,SDL_SCANCODE_F9,SDL_SCANCODE_F10,SDL_SCANCODE_F11,SDL_SCANCODE_F12,SDL_SCANCODE_INSERT=73,SDL_SCANCODE_HOME,SDL_SCANCODE_PAGEUP,SDL_SCANCODE_END=77,SDL_SCANCODE_PAGEDOWN,SDL_SCANCODE_ESCAPE=41,SDL_SCANCODE_BACKSPACE=42,SDL_SCANCODE_DELETE=76,SDL_SCANCODE_LCTRL=224,SDL_SCANCODE_LSHIFT,SDL_SCANCODE_LALT,SDL_SCANCODE_RCTRL=228,SDL_SCANCODE_RSHIFT,SDL_SCANCODE_RALT};\n'
prelude+=r"""
typedef int SDL_Keycode;
enum {SDL_KMOD_NONE=0,SDLK_A=97,SDLK_Z=122};
static bool azerty,bepo;
/* Letters on the physical QWERTY keys below; other characters are shown as a space. */
static const int layout_keys[]={20,26,8,21,23,28,24,12,18,19,47,48,4,22,7,9,10,11,13,14,15,51,52,29,27,6,25,5,17,16,54,55,56};
static const char colemak[]="qwfpgjluy;[]arstdhneio'zxcvbkm,./";
static const char dvorak[]="',.pyfgcrl/=aoeuidhtns-;qjkxbmwvz";
static const char full_bepo[]="b po ^vdljzwauie,ctsrnm yx.k'qghf";
static const char* layout;
static int SDL_GetScancodeFromKey(int key,void* mods){
 (void)mods;
 if(layout)return layout_keys[strchr(layout,key)-layout];
 if(bepo){if(key=='z')return 47;if(key=='w')return 48;}
 if(azerty){if(key=='m')return 51;if(key=='a')key='q';else if(key=='q')key='a';else if(key=='z')key='w';else if(key=='w')key='z';}
 return key-'a'+SDL_SCANCODE_A;
}
/* Options screen. */
enum {SDL_EVENT_KEY_DOWN=1,SDL_EVENT_KEY_UP,SDL_EVENT_TEXT_INPUT,SDL_EVENT_MOUSE_BUTTON_DOWN,SDL_EVENT_MOUSE_BUTTON_UP};
enum {SDL_KMOD_SHIFT=3,SDL_KMOD_CTRL=192,SDL_KMOD_ALT=768,SDL_KMOD_GUI=3072,MM_WINDOW_OPTIONS=1};
typedef struct {int type;struct {int scancode,mod;bool repeat;} key;struct {int button;} button;} SDL_Event;
typedef struct {float x,y,w,h;} SDL_FRect;
enum {GOLD,MUTED,MENU_BUTTON_FONT};
static SDL_FRect button_text_bounds(int f,const char* t){(void)f;return (SDL_FRect){0,0,10.0f*(float)strlen(t),20};}
static int options_tab=3;static bool key_gamepad;
static int SDL_GetModState(void){return 0;}
static bool native_menu(void){return true;}
static int mainmenu_ui_window_type_get(void){return MM_WINDOW_OPTIONS;}
static const char* SDL_GetKeyName(int key){static char n[2];n[0]=(char)(key-32);return n;}
static int rows[64],row_count,next_page,headings,fixed_rows;static float lowest;static const char* title="";static const char* fixed[64];
enum {MENU_ROW=40,MENU_CONTROL=34,MENU_VALUE=448};static const float canvas_w=1440;
static float option_label_width(float w){return w/2;}
static SDL_FRect option_control(float x,float y,float w,float width){return (SDL_FRect){x+option_label_width(w),y+3,width,MENU_CONTROL};}
static void menu_pager(float center,float y,int less,int more,int page,int pages){(void)center;(void)y;assert(less==419 && more==420);next_page=page+1<pages;}
static void option_row(float x,float y,float w,const char* t,bool e){(void)x;(void)w;(void)e;title=t;lowest=y;}
static void option_section(float x,float y,float w,const char* t){(void)x;(void)w;assert(*t);headings++;lowest=y;}
static void option_fixed(SDL_FRect r,const char* t){assert(r.w==MENU_VALUE && r.w>=10*strlen(t));assert(*t && *title);fixed[fixed_rows++]=title;}
static const char* game_text(const char* t){return t;}
static const char* menu_text(int i){(void)i;return "Game";}
static const char* modern_intgame_text(int i){(void)i;return "Inventory";}
static void option_button(SDL_FRect r,int action,const char* t,bool on,bool e){
 (void)r;(void)t;(void)on;(void)e;if(action>=3100)rows[row_count++]=action-3100;
}
static void option_tab(SDL_FRect r,int action,const char* t,bool open,bool e){option_button(r,action,t,open,e);}
static void button(SDL_FRect r,int action,const char* t,int k,bool on,bool e){(void)r;(void)t;(void)k;(void)on;if(action==420)next_page=e;}
static void button_label(int a,const char* t,SDL_FRect r,bool b,int c){(void)a;(void)t;(void)r;(void)b;(void)c;}
static void draw_pad_options(float x,float y,float w,float foot){(void)x;(void)y;(void)w;(void)foot;}
static bool pad_options_action(int a){(void)a;return false;}
static float fminf_(float a,float b){return a<b?a:b;}
#define fminf fminf_
static float fmaxf_(float a,float b){return a>b?a:b;}
#define fmaxf fmaxf_
static SDL_Keycode SDL_GetKeyFromScancode(int key,int mods,bool event){(void)mods;(void)event;
 if(layout){for(int i=0;layout[i];i++)if(layout_keys[i]==key)return layout[i];return 0;}
 return azerty&&key==51?'m':key>=4&&key<=29?key-4+'a':0;}
"""
# Each row must show its own label and use the action that its click handler accepts.
label=keys[keys.index('static const char* key_label(int i)'):]
for binding,english in (('PREVIOUS','Previous party member'),('NEXT','Next party member')):
    line=next(x for x in label.splitlines() if 'KB_PARTY_'+binding in x)
    assert line.endswith('"'+english+'");'),line
assert 'option_button(option_control(x,yy,w,MENU_VALUE),key_action(i),' in function(keys,'draw_key_options')
code=prelude+keys[keys.index('enum {KB_'):keys.index('static const char* tr(')]
code+='\n'.join(function(keys,n) for n in ['key_default','key_drop_repeated','key_clear_shadowed','key_reset_defaults','key_is_shift','key_is_modifier','key_is_digit','key_chord','key_symbol_name','key_name','key_slot_name','key_group_label','key_fixed_label','key_fixed_name','key_save','key_allowed','key_allowed_for','key_test_build_id','key_load','key_assign','key_options_event','draw_key_options','key_options_action'])
# The shoulder buttons of a controller turn the pages before they leave the tab.
pad=(root/'modern_gamepad_ui.inc').read_text()
start=pad.index('        if(options_tab==3 && (pad_focus_index<0')
code+='static int pad_focus_index=-1;static struct {int action;} pad_focus_nodes[1];\n'
code+='static bool pad_action_available(int action){return action==419?key_page>0:action==420 && next_page;}\n'
code+='static bool pad_shoulder(int step){\n'+pad[start:pad.index('        pad_select_tab(options_actions[',start)]+'    return false;\n}\n'
code+=notes[notes.index('typedef struct JournalMark'):notes.index('static void notebook_action')]
code+=r'''
static void capture(int command,int key,int mod){
    SDL_Event e={.type=SDL_EVENT_KEY_DOWN,.key={key,mod,false}};
    assert(key_options_action(key_action(command)) && key_edit==command);
    assert(key_options_event(&e));
}
static void force_key(void){
    /* Files from earlier versions gain Left Shift next to any custom Shift chord. */
    FILE* f=fopen("modern-ui/keys.ini","w");assert(f);
    fprintf(f,"version=4\n%d=%d\n%d=%d\n",KB_INVENTORY,SDL_SCANCODE_Z|KEY_SHIFT,KB_RUN,SDL_SCANCODE_Y);fclose(f);
    key_load();assert(KB_FORCE_ATTACK==33 && KB_RUN==32);
    assert(key_binding[KB_INVENTORY]==(SDL_SCANCODE_Z|KEY_SHIFT) && key_binding[KB_RUN]==SDL_SCANCODE_Y);
    assert(key_binding[KB_FORCE_ATTACK]==SDL_SCANCODE_LSHIFT && !strcmp(key_name(KB_FORCE_ATTACK),"Maj gauche"));
    /* A bare Shift is captured for this command alone. Others wait for the full chord. */
    capture(KB_FORCE_ATTACK,SDL_SCANCODE_RSHIFT,SDL_KMOD_SHIFT);
    assert(key_edit<0 && key_binding[KB_FORCE_ATTACK]==SDL_SCANCODE_RSHIFT && !strcmp(key_name(KB_FORCE_ATTACK),"Maj droite"));
    key_load();assert(key_binding[KB_FORCE_ATTACK]==SDL_SCANCODE_RSHIFT);
    for(int i=0;i<KB_FORCE_ATTACK;i++) {
        int before=key_binding[i];
        capture(i,SDL_SCANCODE_LSHIFT,SDL_KMOD_SHIFT);assert(key_edit==i && key_binding[i]==before && !*key_status);
        assert(!key_assign(i,SDL_SCANCODE_LSHIFT) && !key_assign(i,SDL_SCANCODE_RSHIFT));
    }
    capture(KB_MAP,SDL_SCANCODE_LSHIFT,SDL_KMOD_SHIFT);
    capture(KB_MAP,SDL_SCANCODE_B,SDL_KMOD_SHIFT);assert(key_edit<0 && key_binding[KB_MAP]==(SDL_SCANCODE_B|KEY_SHIFT));
    /* Ctrl and Alt are not offered for this command, nor Shift pressed with them. */
    const int refused[]={SDL_SCANCODE_LCTRL,SDL_SCANCODE_RCTRL,SDL_SCANCODE_LALT};
    for(int i=0;i<3;i++) {
        capture(KB_FORCE_ATTACK,refused[i],i<2?SDL_KMOD_CTRL:SDL_KMOD_ALT);
        assert(key_edit==KB_FORCE_ATTACK && !key_assign(KB_FORCE_ATTACK,refused[i]));
    }
    capture(KB_FORCE_ATTACK,SDL_SCANCODE_LSHIFT,SDL_KMOD_SHIFT|SDL_KMOD_CTRL);
    assert(!key_assign(KB_FORCE_ATTACK,SDL_SCANCODE_LSHIFT|KEY_SHIFT));
    assert(key_binding[KB_FORCE_ATTACK]==SDL_SCANCODE_RSHIFT);
    /* Ordinary keys, conflicts and clearing work as for other commands. */
    capture(KB_FORCE_ATTACK,SDL_SCANCODE_Y,0);assert(key_binding[KB_FORCE_ATTACK]==SDL_SCANCODE_RSHIFT && *key_status);
    capture(KB_FORCE_ATTACK,SDL_SCANCODE_J,0);assert(key_binding[KB_FORCE_ATTACK]==SDL_SCANCODE_J);
    capture(KB_MAP,SDL_SCANCODE_J,0);assert(key_binding[KB_MAP]==(SDL_SCANCODE_B|KEY_SHIFT) && *key_status);
    capture(KB_FORCE_ATTACK,SDL_SCANCODE_BACKSPACE,0);assert(!key_binding[KB_FORCE_ATTACK]);
    key_load();assert(!key_binding[KB_FORCE_ATTACK]);
    /* Shift or Ctrl written by hand for the wrong command is ignored. */
    f=fopen("modern-ui/keys.ini","w");assert(f);
    fprintf(f,"version=4\n%d=%d\n%d=%d\n",KB_MAP,SDL_SCANCODE_LSHIFT,KB_FORCE_ATTACK,SDL_SCANCODE_LCTRL);fclose(f);
    key_load();assert(key_binding[KB_MAP]==SDL_SCANCODE_G && key_binding[KB_FORCE_ATTACK]==SDL_SCANCODE_LSHIFT);
}
static void write_keys(const char* text){FILE* f=fopen("modern-ui/keys.ini","w");assert(f);fputs(text,f);fclose(f);}
/* Orders, quick slots, inventory members, Alt attack and fate. */
static void later_keys(void){
    /* Saved numbers must never move. */
    assert(KB_PARTY_PREVIOUS==20 && KB_PARTY_NEXT==21 && KB_ORDER_WALK==34 && KB_ORDER_FOLLOW==39 && KB_SLOT_1==40 && KB_SLOT_10==49 && KB_NEXT==50 && KB_PREVIOUS==51 && KB_ALT==52 && KB_FATE==53);
    write_keys("version=4\n0=17\n");key_load(); /* Inventory on N, as an earlier version saves it. */
    assert(key_binding[KB_INVENTORY]==SDL_SCANCODE_N && key_binding[KB_ORDER_WALK]==SDL_SCANCODE_F1 && key_binding[KB_ORDER_FOLLOW]==SDL_SCANCODE_F6);
    assert(key_binding[KB_SLOT_1]==SDL_SCANCODE_1 && key_binding[KB_SLOT_10]==SDL_SCANCODE_0 && key_binding[KB_FATE]==SDL_SCANCODE_F);
    assert(key_binding[KB_NEXT]==SDL_SCANCODE_TAB && key_binding[KB_PREVIOUS]==(SDL_SCANCODE_TAB|KEY_SHIFT) && key_binding[KB_ALT]==SDL_SCANCODE_LALT);
    /* The player's own Tab, Shift+Tab and F win over the new defaults. */
    write_keys("version=4\n3=43\n17=65579\n32=9\n");key_load();
    assert(key_binding[KB_MAP]==SDL_SCANCODE_TAB && key_binding[KB_LAST]==(SDL_SCANCODE_TAB|KEY_SHIFT) && key_binding[KB_RUN]==SDL_SCANCODE_F);
    assert(!key_binding[KB_NEXT] && !key_binding[KB_PREVIOUS] && !key_binding[KB_FATE] && key_binding[KB_SLOT_1]==SDL_SCANCODE_1);
    /* A saved later action also wins over the default of an earlier one missing from the file. */
    write_keys("version=4\n40=58\n");key_load();assert(key_binding[KB_SLOT_1]==SDL_SCANCODE_F1 && !key_binding[KB_ORDER_WALK]);
    remove("modern-ui/keys.ini");key_load();
    capture(KB_SLOT_2,SDL_SCANCODE_F3,0);assert(key_edit==KB_SLOT_2 && strstr(key_status,"Déjà") && key_binding[KB_SLOT_2]==SDL_SCANCODE_2);
    capture(KB_SLOT_2,SDL_SCANCODE_Y,SDL_KMOD_SHIFT);assert(key_binding[KB_SLOT_2]==SDL_SCANCODE_2 && strstr(key_status,"deuxième"));
    capture(KB_SLOT_2,SDL_SCANCODE_Y,0);assert(key_binding[KB_SLOT_2]==SDL_SCANCODE_Y);
    capture(KB_ORDER_CLOSE,SDL_SCANCODE_2,0);assert(key_binding[KB_ORDER_CLOSE]==SDL_SCANCODE_2 && !strcmp(key_name(KB_ORDER_CLOSE),"2"));
    /* Only this command takes a bare Alt, from either side. AltGr is refused. */
    capture(KB_MAP,SDL_SCANCODE_LALT,SDL_KMOD_ALT);assert(key_edit==KB_MAP && key_binding[KB_MAP]==SDL_SCANCODE_G);
    capture(KB_ALT,SDL_SCANCODE_Z,0);assert(key_binding[KB_ALT]==SDL_SCANCODE_Z);
    capture(KB_ALT,SDL_SCANCODE_RALT,SDL_KMOD_ALT|SDL_KMOD_CTRL);assert(key_binding[KB_ALT]==SDL_SCANCODE_Z);
    capture(KB_ALT,SDL_SCANCODE_RALT,SDL_KMOD_ALT);assert(key_binding[KB_ALT]==SDL_SCANCODE_LALT && !strcmp(key_name(KB_ALT),"Alt"));
    key_load();assert(key_binding[KB_SLOT_2]==SDL_SCANCODE_Y && key_binding[KB_ORDER_CLOSE]==SDL_SCANCODE_2);
    char name[64];key_slot_name(1,"+",name,sizeof(name));assert(!strcmp(name,"Y"));
    key_slot_name(11,"+",name,sizeof(name));assert(!strcmp(name,"+Y"));
    key_slot_name(9,"+",name,sizeof(name));assert(!strcmp(name,"0"));
    key_binding[KB_SLOT_1]=0;key_slot_name(10,"+",name,sizeof(name));assert(!*name);
}
static void presets(void){
    for(int action=422;action<=424;action++) {
        for(int i=KB_ORDER_WALK;i<KB_COUNT;i++)key_binding[i]=0;
        key_binding[KB_SORT]=SDL_SCANCODE_F1;
        assert(key_options_action(action));
        /* A preset keeps the sorting key, even one that another action has by default. */
        assert(key_binding[KB_SORT]==(action==424?KEY_MOUSE|SDL_BUTTON_MIDDLE:SDL_SCANCODE_F1));
        for(int i=KB_ORDER_WALK;i<KB_COUNT;i++)assert(key_binding[i]==(action!=424 && i==KB_ORDER_WALK?0:key_default(i)));
        key_load();assert(key_binding[KB_FATE]==SDL_SCANCODE_F);
    }
}
static void options_pages(void){
    int seen[KB_COUNT]={0};
    assert(key_options_action(418));
    for(key_page=0,next_page=1;next_page;) {
        row_count=0;draw_key_options(0,0,900,576);
        assert(headings>=1 && row_count+headings<=KEY_ROWS_PER_PAGE && lowest<=44+9*40);
        headings=0;
        for(int i=0;i<row_count;i++)seen[rows[i]]++;
        if(next_page)assert(key_options_action(420));
    }
    for(int i=0;i<KB_COUNT;i++)assert(seen[i]==1);
    /* Fixed shortcuts are listed once each and never registered as buttons. */
    assert(fixed_rows==KF_END-KF_FIRST);
    for(int i=0;i<fixed_rows;i++)for(int j=0;j<i;j++)assert(strcmp(fixed[i],fixed[j]));
    for(int i=KF_FIRST;i<KF_END;i++){assert(*key_fixed_label(i) && *key_fixed_name(i));}
    int last=key_page,turned=0;key_edit=-1;
    while(pad_shoulder(-1)){turned++;row_count=fixed_rows=0;draw_key_options(0,0,900,576);}
    assert(!key_page && turned==last);
    while(pad_shoulder(1)){turned--;row_count=fixed_rows=0;draw_key_options(0,0,900,576);}
    assert(key_page==last && !turned);
    assert(key_options_action(541) && key_page==last && key_options_action(540) && key_page==last-1);
    key_edit=KB_MAP;assert(key_options_action(541) && key_page==last-1 && key_edit==KB_MAP);key_edit=-1;
    key_page=0;assert(key_options_action(540) && !key_page && key_options_action(541) && key_page==1);
    /* Clearing the Alt attack key also clears the gesture that shares it. */
    key_reset_defaults(key_binding);assert(!strcmp(key_fixed_name(KF_DRAG),"Alt + clic"));
    key_binding[KB_ALT]=0;assert(!strcmp(key_fixed_name(KF_DRAG),"Aucune"));key_reset_defaults(key_binding);
}
int main(void){
    assert(mkdir("modern-ui",0700)==0);
    key_load();assert(key_binding[KB_INVENTORY]==SDL_SCANCODE_I && key_binding[KB_SORT]==(KEY_MOUSE|SDL_BUTTON_MIDDLE));
    assert(KB_COMBAT==15 && key_binding[KB_COMBAT]==SDL_SCANCODE_R);
    assert(!key_assign(KB_INVENTORY,SDL_SCANCODE_L));
    assert(key_binding[KB_INVENTORY]==SDL_SCANCODE_I && *key_status);
    assert(!key_assign(KB_INVENTORY,40)); /* Return belongs to modal controls. */
    assert(key_assign(KB_INVENTORY,SDL_SCANCODE_B));
    assert(key_assign(KB_COMBAT,SDL_SCANCODE_E|KEY_SHIFT));
    assert(!key_assign(KB_INVENTORY,SDL_SCANCODE_E|KEY_SHIFT));
    assert(!key_assign(KB_COMBAT,SDL_SCANCODE_E|(1<<20)));
    assert(key_assign(KB_UP,0)); /* An unbound camera direction must stay unbound. */
    assert(KB_SORT==16);
    assert(key_assign(KB_SORT,SDL_SCANCODE_B|KEY_SHIFT));
    assert(!key_assign(KB_SORT,SDL_SCANCODE_L));
    memset(key_binding,0,sizeof(key_binding));key_load();assert(key_binding[KB_SORT]==(SDL_SCANCODE_B|KEY_SHIFT));
    assert(key_assign(KB_SORT,KEY_MOUSE|SDL_BUTTON_X1|KEY_SHIFT));
    key_load();assert(key_binding[KB_SORT]==(KEY_MOUSE|SDL_BUTTON_X1|KEY_SHIFT));
    assert(!key_assign(KB_COMBAT,KEY_MOUSE|SDL_BUTTON_MIDDLE));
    assert(!key_assign(KB_SORT,KEY_MOUSE|1));
    assert(key_assign(KB_SORT,0));key_load();assert(!key_binding[KB_SORT]);
    assert(key_binding[KB_INVENTORY]==SDL_SCANCODE_B && key_binding[KB_UP]==0);
    assert(key_binding[KB_END]==SDL_SCANCODE_E && key_binding[KB_COMBAT]==(SDL_SCANCODE_E|KEY_SHIFT));
    FILE* f=fopen("modern-ui/keys.ini","w");assert(f);fputs("0=13\n1=13\n",f);fclose(f);
    key_load();assert(key_binding[KB_INVENTORY]==SDL_SCANCODE_I && key_binding[KB_SORT]==(KEY_MOUSE|SDL_BUTTON_MIDDLE)); /* Reject ambiguous file. */
    f=fopen("modern-ui/keys.ini","w");assert(f);fputs("inventory_middle_sort=0\n",f);fclose(f);
    key_load();assert(key_binding[KB_SORT]==0); /* Migrate an old disabled gesture to no binding. */
    key_save();f=fopen("modern-ui/keys.ini","r");assert(f);char line[128];while(fgets(line,sizeof(line),f))assert(!strstr(line,"inventory_middle_sort"));fclose(f);
    f=fopen("modern-ui/keys.ini","w");assert(f);fprintf(f,"16=%d\ninventory_middle_sort=0\n",KEY_MOUSE|SDL_BUTTON_MIDDLE);fclose(f);
    key_load();assert(key_binding[KB_SORT]==(KEY_MOUSE|SDL_BUTTON_MIDDLE));
    /* Upgrade a complete previous default profile without changing its sort preference. */
    f=fopen("modern-ui/keys.ini","w");assert(f);
    for(int i=0;i<KB_SORT;i++)fprintf(f,"%d=%d\n",i,key_legacy_defaults[i]);
    fprintf(f,"16=%d\n",KEY_MOUSE|SDL_BUTTON_X2);fclose(f);
    key_load();assert(key_binding[KB_COMBAT]==SDL_SCANCODE_R && key_binding[KB_REST]==SDL_SCANCODE_H);
    assert(key_binding[KB_JOURNAL]==SDL_SCANCODE_L && key_binding[KB_LAST]==(SDL_SCANCODE_A|KEY_SHIFT));
    assert(key_binding[KB_SORT]==(KEY_MOUSE|SDL_BUTTON_X2));
    /* A custom sort gesture conflicting with a new default retains the old profile. */
    f=fopen("modern-ui/keys.ini","w");assert(f);
    for(int i=0;i<KB_SORT;i++)fprintf(f,"%d=%d\n",i,key_legacy_defaults[i]);
    fprintf(f,"16=%d\n",SDL_SCANCODE_H|KEY_SHIFT);fclose(f);
    key_load();assert(key_binding[KB_SORT]==(SDL_SCANCODE_H|KEY_SHIFT));
    assert(key_binding[KB_REST]==SDL_SCANCODE_R);
    /* A customized old profile retains every existing assignment, even when it owns Shift+A. */
    f=fopen("modern-ui/keys.ini","w");assert(f);
    for(int i=0;i<=KB_SORT;i++)fprintf(f,"%d=%d\n",i,i==KB_INVENTORY?(SDL_SCANCODE_A|KEY_SHIFT):key_legacy_defaults[i]);
    fclose(f);key_load();assert(key_binding[KB_INVENTORY]==(SDL_SCANCODE_A|KEY_SHIFT));
    assert(key_binding[KB_COMBAT]==(SDL_SCANCODE_SPACE|KEY_SHIFT) && key_binding[KB_LAST]==0);
    /* A player who already uses Space keeps it. The HUD switch stays available. */
    f=fopen("modern-ui/keys.ini","w");assert(f);
    fprintf(f,"version=4\n%d=%d\n",KB_END,SDL_SCANCODE_SPACE);fclose(f);
    key_load();assert(key_binding[KB_END]==SDL_SCANCODE_SPACE && !key_binding[KB_MODE]);
    assert(key_binding[KB_HUD]==SDL_SCANCODE_U);
    f=fopen("modern-ui/keys.ini","w");assert(f);
    fprintf(f,"version=4\n%d=%d\n",KB_INVENTORY,SDL_SCANCODE_U);fclose(f);
    key_load();assert(key_binding[KB_INVENTORY]==SDL_SCANCODE_U && !key_binding[KB_HUD]);
    /* Files from earlier versions gain the engine commands, unless a custom action owns the key. */
    assert(key_binding[KB_QUICK_SAVE]==SDL_SCANCODE_F7 && key_binding[KB_AIM_LEG]==SDL_SCANCODE_SLASH);
    f=fopen("modern-ui/keys.ini","w");assert(f);
    fprintf(f,"version=4\n%d=%d\n%d=%d\n",KB_INVENTORY,SDL_SCANCODE_X,KB_MAP,SDL_SCANCODE_O);fclose(f);
    key_load();assert(key_binding[KB_INVENTORY]==SDL_SCANCODE_X && !key_binding[KB_RUN]);
    assert(key_binding[KB_MAP]==SDL_SCANCODE_O && !key_binding[KB_OPTIONS]);
    assert(key_assign(KB_QUICK_SAVE,SDL_SCANCODE_J) && key_assign(KB_INVENTORY,SDL_SCANCODE_F7));
    assert(!key_assign(KB_QUICK_LOAD,SDL_SCANCODE_F1) && strstr(key_status,"Déjà") && !key_assign(KB_QUICK_LOAD,SDL_SCANCODE_F11) && strstr(key_status,"réservée"));
    key_load();assert(key_binding[KB_QUICK_SAVE]==SDL_SCANCODE_J && key_binding[KB_INVENTORY]==SDL_SCANCODE_F7);
    assert(key_assign(KB_HUD,SDL_SCANCODE_U|KEY_SHIFT));
    key_load();assert(key_binding[KB_HUD]==(SDL_SCANCODE_U|KEY_SHIFT));
    force_key();later_keys();presets();options_pages();
    /* Logical menu letters follow AZERTY; camera directions retain physical WASD. */
    assert(remove("modern-ui/keys.ini")==0);azerty=true;key_load();
    assert(key_binding[KB_LAST]==(SDL_SCANCODE_Q|KEY_SHIFT));
    assert(key_binding[KB_HUD]==SDL_SCANCODE_U);
    assert(key_binding[KB_UP]==SDL_SCANCODE_W && key_binding[KB_LEFT]==SDL_SCANCODE_A);
    for(int i=0;i<KB_COUNT;i++)for(int j=0;j<i;j++)assert(!key_binding[i] || key_binding[i]!=key_binding[j]);
    assert(key_binding[KB_SPELLS]==51);
    assert(key_assign(KB_SPELLS,51));key_load();assert(key_binding[KB_SPELLS]==51);
    /* The party keys keep their physical place on AZERTY. */
    assert(key_binding[KB_PARTY_PREVIOUS]==SDL_SCANCODE_LEFTBRACKET && key_binding[KB_PARTY_NEXT]==SDL_SCANCODE_RIGHTBRACKET);
    assert(key_options_action(422) && key_options_action(423));
    assert(key_binding[KB_PARTY_PREVIOUS]==SDL_SCANCODE_LEFTBRACKET && key_binding[KB_PARTY_NEXT]==SDL_SCANCODE_RIGHTBRACKET);
    azerty=false;
    /* Upgrading a complete profile keeps every saved choice and adds the new keys. */
    f=fopen("modern-ui/keys.ini","w");assert(f);fprintf(f,"version=4\n");
    for(int i=0;i<=KB_HUD;i++)fprintf(f,"%d=%d\n",i,i==KB_MAP?SDL_SCANCODE_N:key_defaults[i]);
    fclose(f);key_load();
    for(int i=0;i<KB_COUNT;i++)assert(key_binding[i]==(i==KB_MAP?SDL_SCANCODE_N:key_defaults[i]));
    /* The editor accepts brackets for any action, reports conflicts and saves the result. */
    assert(!key_assign(KB_MAP,SDL_SCANCODE_LEFTBRACKET) && *key_status);
    assert(key_assign(KB_PARTY_PREVIOUS,SDL_SCANCODE_B) && key_assign(KB_MAP,SDL_SCANCODE_LEFTBRACKET));
    assert(key_assign(KB_PARTY_NEXT,0));
    memset(key_binding,0,sizeof(key_binding));key_load();
    assert(key_binding[KB_PARTY_PREVIOUS]==SDL_SCANCODE_B && key_binding[KB_MAP]==SDL_SCANCODE_LEFTBRACKET && !key_binding[KB_PARTY_NEXT]);
    /* An existing binding on a bracket key wins over the new default. */
    f=fopen("modern-ui/keys.ini","w");assert(f);
    fprintf(f,"version=4\n%d=%d\n",KB_INVENTORY,SDL_SCANCODE_RIGHTBRACKET);fclose(f);
    key_load();assert(key_binding[KB_INVENTORY]==SDL_SCANCODE_RIGHTBRACKET && !key_binding[KB_PARTY_NEXT]);
    assert(key_binding[KB_PARTY_PREVIOUS]==SDL_SCANCODE_LEFTBRACKET);
    /* BÉPO: movement presets own the shared physical key and survive a restart. */
    assert(remove("modern-ui/keys.ini")==0);bepo=true;
    for(int preset=422;preset<=423;preset++){
        assert(key_options_action(preset));
        int up=key_binding[KB_UP],previous=key_binding[KB_PARTY_PREVIOUS],next=key_binding[KB_PARTY_NEXT];
        assert(up==(preset==422?47:48) && previous==(preset==422?0:47) && next==(preset==422?48:0));
        key_load();assert(key_binding[KB_UP]==up && key_binding[KB_PARTY_PREVIOUS]==previous && key_binding[KB_PARTY_NEXT]==next);
    }
    bepo=false;
    /* Dvorak has O on a movement key, which keeps moving. A preset keeps a sorting key that is also a default. */
    layout=dvorak;assert(remove("modern-ui/keys.ini")==0);key_load();
    assert(key_binding[KB_DOWN]==SDL_SCANCODE_S && !key_binding[KB_OPTIONS]);layout=NULL;
    assert(key_assign(KB_RUN,0) && key_assign(KB_SORT,SDL_SCANCODE_X) && key_options_action(423));
    key_load();assert(key_binding[KB_SORT]==SDL_SCANCODE_X && !key_binding[KB_RUN]);
    assert(key_assign(KB_MAP,SDL_SCANCODE_N) && key_assign(KB_SORT,SDL_SCANCODE_G) && key_options_action(422));
    key_load();assert(key_binding[KB_MAP]==SDL_SCANCODE_G && !key_binding[KB_SORT]);
    /* Movement keeps the physical WASD keys. A command letter there has no default,
       and saved choices survive a restart. Files saved with the shared key load too. */
    const char* layouts[]={colemak,dvorak,full_bepo};
    for(int n=0;n<3;n++){
        layout=layouts[n];assert(strlen(layout)==sizeof(layout_keys)/sizeof(*layout_keys));
        int free_key=SDL_GetScancodeFromKey('y',NULL);
        remove("modern-ui/keys.ini");key_load();
        for(int i=0;i<KB_COUNT;i++){
            bool lost=false;
            for(int move=KB_UP;move<=KB_RIGHT;move++)lost|=(i<KB_UP || i>KB_RIGHT) && key_default(i)==key_default(move);
            for(int j=0;i>=KB_LAST && j<i;j++)lost|=key_default(i)==key_default(j);
            assert(key_binding[i]==(lost?0:key_default(i)));
        }
        assert(key_assign(KB_MAP,free_key));
        int saved[KB_COUNT];memcpy(saved,key_binding,sizeof(saved));
        key_load();assert(!memcmp(key_binding,saved,sizeof(saved)));
        f=fopen("modern-ui/keys.ini","w");assert(f);fprintf(f,"version=4\n");
        for(int i=0;i<KB_COUNT;i++){
             bool moved=false;for(int move=KB_UP;move<=KB_RIGHT;move++)moved|=key_default(i)==key_default(move);
             fprintf(f,"%d=%d\n",i,moved?key_default(i):saved[i]);
         }
        fclose(f);key_load();assert(!memcmp(key_binding,saved,sizeof(saved)));
        for(int preset=422;preset<=424;preset++){
            assert(key_options_action(preset));
            memcpy(saved,key_binding,sizeof(saved));
            for(int i=0;i<KB_COUNT;i++)for(int j=0;j<i;j++)assert(!saved[i] || saved[i]!=saved[j]);
            key_load();assert(!memcmp(key_binding,saved,sizeof(saved)));
        }
        /* The QWERTY preset moves by letter, so no command is lost on Colemak. */
        assert(key_options_action(423));
        if(layout==colemak)assert(key_binding[KB_COMBAT]==key_default(KB_COMBAT));
    }
    layout=NULL;
    /* Earlier test builds numbered the commands otherwise; the player's keys follow. */
    write_keys("version=3\n3=43\n33=0\n34=5\n35=58\n41=62\n");key_load();
    assert(key_binding[KB_MAP]==43 && !key_binding[KB_FORCE_ATTACK] && key_binding[KB_ORDER_WALK]==58 && key_binding[KB_SLOT_1]==62);
    write_keys("version=2\n19=5\n20=66\n38=17\n");key_load();
    assert(key_binding[KB_HUD]==5 && key_binding[KB_QUICK_SAVE]==66 && key_binding[KB_ORDER_FOLLOW]==17);
    assert(key_assign(KB_MAP,SDL_SCANCODE_V));int moved_slot=key_binding[KB_ORDER_FOLLOW];key_load();
    assert(key_binding[KB_ORDER_FOLLOW]==moved_slot && key_binding[KB_MAP]==SDL_SCANCODE_V);
    /* Every row has its own action, clear of the other menu buttons. */
    for(int i=0;i<KB_COUNT;i++){
        assert(key_action(i)>699 && key_row_action(key_action(i)));
        key_edit=-1;assert(key_options_action(key_action(i)) && key_edit==i);
    }
    assert(!key_options_action(500) && !key_options_action(501) && !key_options_action(678));
    key_edit=-1;key_page=0;
    for(int i=0;i<KB_COUNT;i++)assert(key_options_action(420));
    int shown_rows[KEY_ROWS_PER_PAGE],shown_count;assert(key_page==key_layout(0,shown_rows,&shown_count)-1);
    notebook_sync();assert(tracked_quest==-1 && !map_memo_count);
    tracked_quest=1024;journal_marks[journal_mark_count++]=(JournalMark){1,1024};
    map_memos[map_memo_count++]=(MapMemo){.mode=2,.map=504,.townmap=17,.x=120,.y=-53,.text="Entrée derrière l’église"};
    assert(notebook_save());
    tracked_quest=1025;assert(notebook_save());tracked_quest=1024;assert(notebook_save());
    pc=2;notebook_sync();assert(!journal_mark_count && !map_memo_count && tracked_quest==-1);
    map_memos[map_memo_count++]=(MapMemo){.mode=0,.map=0,.x=32,.y=17,.text="Second character"};assert(notebook_save());
    pc=1;notebook_sync();assert(tracked_quest==1024 && journal_mark_index(1,1024)==0);
    assert(map_memo_count==1 && map_memos[0].map==504 && map_memos[0].townmap==17 && map_memos[0].x==120 && map_memos[0].y==-53);
    assert(!strcmp(map_memos[0].text,"Entrée derrière l’église"));
    assert(journal_mark_index(0,1024)==-1); /* IDs are scoped by chapter. */
    puts("PASS: conflicts, reserved keys, rebinding/unbinding round-trip, corrupt-file fallback and per-character UTF-8 notes");
}
'''
with tempfile.TemporaryDirectory(prefix='arcanum-preferences-') as d:
    p=Path(d);(p/'test.c').write_text(code)
    subprocess.run([*shlex.split(os.environ.get('CC','cc')),'-std=c17','-Wall','-Wextra','-Wno-unused-variable',str(p/'test.c'),'-o',str(p/'test')],check=True)
    subprocess.run([str(p/'test')],cwd=p,check=True)
