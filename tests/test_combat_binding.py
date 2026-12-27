#!/usr/bin/env python3
"""Check combat chords, end-turn separation and physical key ownership."""
from pathlib import Path
import os
import re
import shlex
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
ui = (root / 'source/src/ui/modern_ui.c').read_text()
keys = (root / 'source/src/ui/modern_keys.inc').read_text()

def function(source, signature):
    start = source.index(signature + '\n{')
    return source[start:source.index('\n}', start) + 2]

code = r'''
#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>
typedef int SDL_Scancode;
enum {SDL_BUTTON_MIDDLE=2};
enum {SDL_SCANCODE_UNKNOWN, SDL_SCANCODE_TAB=43, SDL_SCANCODE_SPACE=44, SDL_SCANCODE_LEFTBRACKET=47, SDL_SCANCODE_RIGHTBRACKET=48, SDL_SCANCODE_COMMA=54, SDL_SCANCODE_PERIOD=55, SDL_SCANCODE_SLASH=56,
    SDL_SCANCODE_F1=58, SDL_SCANCODE_F2, SDL_SCANCODE_F3, SDL_SCANCODE_F4, SDL_SCANCODE_F5, SDL_SCANCODE_F6, SDL_SCANCODE_F7, SDL_SCANCODE_F8, SDL_SCANCODE_F9, SDL_SCANCODE_F10, SDL_SCANCODE_F11, SDL_SCANCODE_F12,
    SDL_SCANCODE_HOME=74, SDL_SCANCODE_LSHIFT=225, SDL_SCANCODE_LALT=226, SDL_SCANCODE_RSHIFT=229, SDL_SCANCODE_COUNT=512, SDLK_F=1009};
enum {SDL_KMOD_SHIFT=3, SDL_KMOD_CTRL=192, SDL_KMOD_ALT=768, SDL_KMOD_GUI=3072};
enum {SDL_EVENT_KEY_DOWN, SDL_EVENT_KEY_UP, INTGAME_MODE_DIALOG=10};
typedef struct {int type; struct {int scancode,mod; bool repeat; int key;} key;} SDL_Event;
// SDL controller behavior is covered by check-gamepad; model event ownership here.
static int gamepad;
static bool gamepad_consumed;
static bool modern_pad_event(int* pad,SDL_Event* event){(void)pad;(void)event;return gamepad_consumed;}
enum {SDL_EVENT_MOUSE_MOTION=100};
static bool pad_owns_pointer;
static bool active,panel,typing;
static bool hud_hidden,click_captured,party_capture;
static int button_count,pressed_action,party_menu_obj,maintained_pressed_id,redraws;
static void tig_window_invalidate_rect(void* rect){assert(!rect);redraws++;}
static int mode,pending_action=-1,tactical_pressed_actor;
static void* window;
static bool SDL_TextInputActive(void* w){(void)w;return typing;}
static bool modern_camera_enabled(void){return !panel;}
static bool follow_camera;
static unsigned follow_walk_taps;
static bool modern_follow_camera_active(void){return follow_camera && !active && !panel;}
static bool native_panel(void){return panel;}
static int intgame_mode_get(void){return mode;}
static bool tactical_active(void){return active;}
static int combat_input_actor(void){return 42;}
static bool tig_movie_is_playing(void){return false;}
static bool tactical_camera_event(SDL_Event* e){(void)e;return false;}
static bool view_slide_event(SDL_Event* e){(void)e;return false;}
static void hotbar_event(SDL_Event* e){(void)e;}
static int log_toggles;
static void tactical_log_toggle(void){log_toggles++;}
enum {SDL_KMOD_NONE=0,SDL_KMOD_NUM=0x1000,UI_MSG_TYPE_FEEDBACK=6};
#define ALWAYS_RUN_KEY "always run"
typedef struct {int type;const char* str;} UiMessage;
static bool journal,menu,online,running,state[SDL_SCANCODE_COUNT];
static int settings,mods,notices;
static char notice[256];
static int screenshots;
static int tig_video_screenshot_make(void){return ++screenshots;}
static int SDL_GetKeyFromScancode(int key,int m,bool e){(void)m;(void)e;return 1000+key;}
static int SDL_GetModState(void){return mods;}
static bool* SDL_GetKeyboardState(void* n){(void)n;return state;}
static bool mainmenu_ui_is_active(void){return menu;}
static bool tig_net_is_active(void){return online;}
static int player_get_local_pc_obj(void){return 1;}
static bool get_always_run(int o){(void)o;return running;}
static int settings_get_value(int* s,const char* k){assert(s==&settings && !strcmp(k,ALWAYS_RUN_KEY));return running;}
static void set_always_run(bool v){running=v;}
static const char* tr(const char* fr,const char* en){(void)fr;return en;}
static void to_game(const char* a,char* b,size_t n){snprintf(b,n,"%s",a);}
static void intgame_message_window_display_msg(UiMessage* m){assert(m->type==UI_MSG_TYPE_FEEDBACK);snprintf(notice,sizeof(notice),"%s",m->str);notices++;}
'''
code += 'enum {' + ','.join(f'SDL_SCANCODE_{chr(65+i)}={i+4}' for i in range(26)) + '};\n'
code += 'enum {' + ','.join(f'SDL_SCANCODE_{(i+1)%10}={i+30}' for i in range(10)) + '};\n'
code += "static int SDL_GetScancodeFromKey(int key,void* mods){(void)mods;return key-'a'+SDL_SCANCODE_A;}\n"
code += keys[keys.index('enum {KB_'):keys.index('static const char* tr(')]
code += keys[keys.index('static int key_chord'):keys.index('static const char* key_name')]
code += function(keys, 'static int key_default(int i)')
code += function(ui, 'static void toggle_hud(void)')
code += keys[keys.index('static int key_command_find('):]
code += function(ui, 'static bool handle_binding_event(SDL_Event* event)')
code += '\nstatic bool handle_ui_event(SDL_Event* e){return handle_binding_event(e);}\n'
code += 'static void world_button_press(const SDL_Event* e,bool consumed){(void)e;(void)consumed;}\n'
code += function(ui, 'static bool handle_event(SDL_Event* event)')
code += r'''
static bool press(int key,int mods){
    SDL_Event e={.type=SDL_EVENT_KEY_DOWN,.key={key,mods,false}};
    pending_action=-1;
    bool consumed=handle_event(&e);
    e.type=SDL_EVENT_KEY_UP;handle_event(&e);
    return consumed;
}
/* Returns the key seen by the engine, or 0 when consumed. Checks both edges. */
static int deliver(int key,int mod){
    SDL_Event e={.type=SDL_EVENT_KEY_DOWN,.key={key,mod,false,1000+key}};
    pending_action=-1;
    int down=handle_event(&e)?0:e.key.scancode;
    if(down)assert(e.key.key==1000+down);
    e=(SDL_Event){.type=SDL_EVENT_KEY_UP,.key={key,0,false,1000+key}}; /* Shift may be released first. */
    int up=handle_event(&e)?0:e.key.scancode;
    assert(up==down);
    return down;
}
/* The held force key: bare Shift passes through untouched, other keys stay away from the engine. */
static void force_attack(void){
    memcpy(key_binding,key_defaults,sizeof(key_binding));
    assert(key_binding[KB_FORCE_ATTACK]==SDL_SCANCODE_LSHIFT && !modern_force_attack_key());
    const int shifts[]={SDL_SCANCODE_LSHIFT,SDL_SCANCODE_RSHIFT};
    for(int bound=0;bound<2;bound++)for(int pressed=0;pressed<2;pressed++) {
        key_binding[KB_FORCE_ATTACK]=shifts[bound];
        assert(deliver(shifts[pressed],SDL_KMOD_SHIFT)==shifts[pressed] && pending_action==-1);
        assert(!key_command_held[shifts[pressed]]);
        state[shifts[pressed]]=true;mods=SDL_KMOD_SHIFT;
        assert(modern_force_attack_key()==(bound==pressed));
        typing=true;assert(!modern_force_attack_key());typing=false;
        /* Shift chords, the second hotbar and extra Shift keep working while it is held. */
        assert(!deliver(SDL_SCANCODE_A,mods) && pending_action==952);
        assert(!deliver(SDL_SCANCODE_H,mods) && pending_action==951);
        assert(!deliver(SDL_SCANCODE_1,mods) && pending_action==310);
        assert(deliver(SDL_SCANCODE_F7,mods)==SDL_SCANCODE_F7);
        state[SDL_SCANCODE_COMMA]=true;assert(modern_aim_key(0));state[SDL_SCANCODE_COMMA]=false;
        /* SDL clears its keyboard state on focus loss, without any release event here. */
        state[shifts[pressed]]=false;mods=0;assert(!modern_force_attack_key());
    }
    /* An ordinary key works like the aim keys, with or without an extra Shift. */
    key_binding[KB_FORCE_ATTACK]=SDL_SCANCODE_Z;
    assert(!deliver(SDL_SCANCODE_Z,0) && !deliver(SDL_SCANCODE_Z,SDL_KMOD_SHIFT) && pending_action==-1 && !running);
    state[SDL_SCANCODE_LSHIFT]=true;assert(!modern_force_attack_key());state[SDL_SCANCODE_LSHIFT]=false;
    state[SDL_SCANCODE_Z]=true;assert(modern_force_attack_key());
    mods=SDL_KMOD_SHIFT;assert(modern_force_attack_key());
    key_binding[KB_LAST]=SDL_SCANCODE_Z|KEY_SHIFT;assert(!modern_force_attack_key());mods=0;
    typing=true;assert(!modern_force_attack_key() && deliver(SDL_SCANCODE_Z,0)==SDL_SCANCODE_Z);typing=false;
    key_binding[KB_FORCE_ATTACK]=0;assert(!modern_force_attack_key());
    memset(state,0,sizeof(state));
}
static void orders(void){
    memcpy(key_binding,key_defaults,sizeof(key_binding));
    for(int i=0;i<6;i++)assert(deliver(SDL_SCANCODE_F1+i,0)==SDL_SCANCODE_F1+i);
    /* A moved order reaches the engine as its original key, which goes quiet. */
    key_binding[KB_ORDER_SPREAD]=SDL_SCANCODE_Z;
    assert(deliver(SDL_SCANCODE_Z,0)==SDL_SCANCODE_F4 && !deliver(SDL_SCANCODE_F4,0));
    key_binding[KB_ORDER_SPREAD]=0;assert(!deliver(SDL_SCANCODE_F4,0) && deliver(SDL_SCANCODE_F3,0)==SDL_SCANCODE_F3);
    key_binding[KB_ORDER_WALK]=SDL_SCANCODE_F2;key_binding[KB_ORDER_ATTACK]=SDL_SCANCODE_F1;
    assert(deliver(SDL_SCANCODE_F1,0)==SDL_SCANCODE_F2 && deliver(SDL_SCANCODE_F2,0)==SDL_SCANCODE_F1);
}
static void slots(void){
    memcpy(key_binding,key_defaults,sizeof(key_binding));
    key_binding[KB_SLOT_3]=SDL_SCANCODE_Z;key_binding[KB_SLOT_4]=SDL_SCANCODE_F2;key_binding[KB_ORDER_ATTACK]=SDL_SCANCODE_4;
    assert(!deliver(SDL_SCANCODE_Z,0) && pending_action==302);
    assert(!deliver(SDL_SCANCODE_Z,SDL_KMOD_SHIFT) && pending_action==312);
    assert(!deliver(SDL_SCANCODE_3,0) && pending_action==-1);
    assert(!deliver(SDL_SCANCODE_3,SDL_KMOD_SHIFT) && pending_action==-1);
    assert(!deliver(SDL_SCANCODE_F2,0) && pending_action==303);
    assert(deliver(SDL_SCANCODE_4,0)==SDL_SCANCODE_F2 && pending_action==-1);
    assert(!deliver(SDL_SCANCODE_0,0) && pending_action==309);
    typing=true;assert(deliver(SDL_SCANCODE_Z,0)==SDL_SCANCODE_Z && deliver(SDL_SCANCODE_3,0)==SDL_SCANCODE_3 && pending_action==-1);typing=false;
    /* Digits answer a conversation whatever they are assigned to. Moved slots do not. */
    mode=INTGAME_MODE_DIALOG;
    for(int key=SDL_SCANCODE_1;key<=SDL_SCANCODE_5;key++)assert(deliver(key,0)==key && pending_action==-1);
    assert(!deliver(SDL_SCANCODE_Z,0) && !deliver(SDL_SCANCODE_F2,0) && pending_action==-1);
    mode=0;
    /* The classic interface reads the original digit. */
    SDL_Event e={.type=SDL_EVENT_KEY_DOWN,.key={SDL_SCANCODE_Z,0,false,0}};
    assert(!key_command_event(&e) && e.key.scancode==SDL_SCANCODE_3);key_command_held[SDL_SCANCODE_Z]=0;
}
static void fate(void){
    memcpy(key_binding,key_defaults,sizeof(key_binding));
    assert(!deliver(SDL_SCANCODE_F,0) && pending_action==4);
    key_binding[KB_FATE]=SDL_SCANCODE_Z;
    assert(!deliver(SDL_SCANCODE_Z,0) && pending_action==4);
    assert(!deliver(SDL_SCANCODE_F,0) && pending_action==-1);
    typing=true;assert(deliver(SDL_SCANCODE_F,0)==SDL_SCANCODE_F && deliver(SDL_SCANCODE_Z,0)==SDL_SCANCODE_Z);typing=false;
    mode=INTGAME_MODE_DIALOG;assert(!deliver(SDL_SCANCODE_Z,0) && pending_action==-1);mode=0;
    SDL_Event e={.type=SDL_EVENT_KEY_DOWN,.key={SDL_SCANCODE_Z,0,false,0}};
    assert(!key_command_event(&e) && e.key.scancode==SDL_SCANCODE_F && e.key.key==SDLK_F);key_command_held[SDL_SCANCODE_Z]=0;
}
static int step(int key,int mod){SDL_Event e={.type=SDL_EVENT_KEY_DOWN,.key={key,mod,false,0}};return key_member_step(&e);}
static void members(void){
    memcpy(key_binding,key_defaults,sizeof(key_binding));
    assert(step(SDL_SCANCODE_TAB,0)==1 && step(SDL_SCANCODE_TAB,SDL_KMOD_SHIFT)==-1 && !step(SDL_SCANCODE_TAB,SDL_KMOD_ALT));
    key_binding[KB_NEXT]=SDL_SCANCODE_N;
    assert(step(SDL_SCANCODE_N,0)==1 && !step(SDL_SCANCODE_TAB,0) && step(SDL_SCANCODE_TAB,SDL_KMOD_SHIFT)==-1);
    /* Nothing happens outside the inventory. */
    assert(!deliver(SDL_SCANCODE_N,0) && pending_action==-1);
}
static void alt_key(void){
    memcpy(key_binding,key_defaults,sizeof(key_binding));
    assert(deliver(SDL_SCANCODE_LALT,SDL_KMOD_ALT)==SDL_SCANCODE_LALT); /* Still highlights objects. */
    assert(!modern_alt_key(false) && !modern_alt_key(true));
    mods=512;assert(modern_alt_key(false) && !modern_alt_key(true)); /* Right Alt. */
    state[SDL_SCANCODE_LALT]=true;assert(modern_alt_key(true));
    key_binding[KB_ALT]=SDL_SCANCODE_Z;assert(!modern_alt_key(false) && !modern_alt_key(true));
    mods=0;state[SDL_SCANCODE_Z]=true;assert(modern_alt_key(false) && modern_alt_key(true));
    typing=true;assert(!modern_alt_key(false));typing=false;
    assert(!deliver(SDL_SCANCODE_Z,0));
    key_binding[KB_ALT]=0;mods=512;assert(!modern_alt_key(false) && !modern_alt_key(true));
    mods=0;memset(state,0,sizeof(state));
}
static void commands(void){
    active=false;
    const int original[]={SDL_SCANCODE_F7,SDL_SCANCODE_F8,SDL_SCANCODE_F10,SDL_SCANCODE_F12,SDL_SCANCODE_O,
        SDL_SCANCODE_HOME,SDL_SCANCODE_COMMA,SDL_SCANCODE_PERIOD,SDL_SCANCODE_SLASH};
    memcpy(key_binding,key_defaults,sizeof(key_binding));
    for(int i=0;i<9;i++){
        if(original[i]==SDL_SCANCODE_F12)continue;
        assert(deliver(original[i],0)==original[i]);
        assert(deliver(original[i],SDL_KMOD_SHIFT)==original[i] && deliver(original[i],SDL_KMOD_CTRL)==original[i]);
    }
    assert(deliver(SDL_SCANCODE_F1,0)==SDL_SCANCODE_F1 && deliver(SDL_SCANCODE_F11,0)==SDL_SCANCODE_F11);
    /* Move quick save to a letter. F7 goes quiet, and can take another action. */
    key_binding[KB_QUICK_SAVE]=SDL_SCANCODE_Z;
    assert(deliver(SDL_SCANCODE_Z,0)==SDL_SCANCODE_F7 && pending_action==-1);
    assert(!deliver(SDL_SCANCODE_F7,0));
    key_binding[KB_INVENTORY]=SDL_SCANCODE_F7;
    assert(!deliver(SDL_SCANCODE_F7,0) && pending_action==2);
    assert(deliver(SDL_SCANCODE_Z,0)==SDL_SCANCODE_F7 && pending_action==-1);
    /* Swapped keys and a Shift combination. */
    key_binding[KB_QUICK_SAVE]=SDL_SCANCODE_F8;key_binding[KB_QUICK_LOAD]=SDL_SCANCODE_A;
    key_binding[KB_LAST]=SDL_SCANCODE_A|KEY_SHIFT;
    assert(deliver(SDL_SCANCODE_F8,0)==SDL_SCANCODE_F7 && deliver(SDL_SCANCODE_A,0)==SDL_SCANCODE_F8);
    assert(!deliver(SDL_SCANCODE_A,SDL_KMOD_SHIFT) && pending_action==952);
    key_binding[KB_LAST]=0;key_binding[KB_QUICK_LOAD]=SDL_SCANCODE_A|KEY_SHIFT;
    assert(deliver(SDL_SCANCODE_A,SDL_KMOD_SHIFT)==SDL_SCANCODE_F8 && !deliver(SDL_SCANCODE_A,0));
    /* Typed letters stay text; function keys still work. */
    memcpy(key_binding,key_defaults,sizeof(key_binding));
    key_binding[KB_QUICK_SAVE]=SDL_SCANCODE_Z;typing=true;
    assert(deliver(SDL_SCANCODE_Z,0)==SDL_SCANCODE_Z && deliver(SDL_SCANCODE_O,0)==SDL_SCANCODE_O);
    screenshots=0;assert(!deliver(SDL_SCANCODE_F12,0) && screenshots==1);
    key_binding[KB_SCREENSHOT]=SDL_SCANCODE_N;
    assert(deliver(SDL_SCANCODE_N,0)==SDL_SCANCODE_N && screenshots==1);
    assert(deliver(SDL_SCANCODE_X,0)==SDL_SCANCODE_X && !running);
    typing=false;
    /* The assigned key takes one screenshot per press over any screen; the old key takes none. */
    screenshots=0;panel=true;assert(!deliver(SDL_SCANCODE_N,0) && screenshots==1);panel=false;
    menu=true;assert(!deliver(SDL_SCANCODE_N,0) && screenshots==2);menu=false;
    active=true;assert(!deliver(SDL_SCANCODE_N,SDL_KMOD_SHIFT) && screenshots==3);active=false;
    deliver(SDL_SCANCODE_F12,0);assert(screenshots==3);
    SDL_Event held={.type=SDL_EVENT_KEY_DOWN,.key={SDL_SCANCODE_N,0,false,0}};
    assert(handle_event(&held));held.key.repeat=true;assert(handle_event(&held) && screenshots==4);
    held.type=SDL_EVENT_KEY_UP;assert(handle_event(&held) && screenshots==4);
    /* Choosing a key for a command does not run it. */
    key_edit=KB_BARS;deliver(SDL_SCANCODE_N,0);assert(screenshots==4);key_edit=-1;
    key_binding[KB_SCREENSHOT]=0;deliver(SDL_SCANCODE_F12,0);deliver(SDL_SCANCODE_N,0);assert(screenshots==4);
    /* Menus keep their own keys; closing Options follow the bindings. */
    menu=true;key_binding[KB_OPTIONS]=SDL_SCANCODE_F10;key_binding[KB_BARS]=0;
    SDL_Event e={.type=SDL_EVENT_KEY_DOWN,.key={SDL_SCANCODE_F10,0,false,0}};
    assert(!key_command_event(&e) && e.key.scancode==SDL_SCANCODE_O);key_command_held[SDL_SCANCODE_F10]=0;
    e.key.scancode=SDL_SCANCODE_Z;assert(!key_command_event(&e) && e.key.scancode==SDL_SCANCODE_Z);
    e.key.scancode=SDL_SCANCODE_O;assert(key_command_event(&e));key_command_held[SDL_SCANCODE_O]=0;
    menu=false;
    /* A panel opened while the key was held owns the release. */
    memcpy(key_binding,key_defaults,sizeof(key_binding));
    e=(SDL_Event){.type=SDL_EVENT_KEY_DOWN,.key={SDL_SCANCODE_F7,0,false,0}};assert(!handle_event(&e));
    panel=true;e.type=SDL_EVENT_KEY_UP;assert(handle_event(&e));panel=false;
    /* Running toggles once per press and says what Ctrl now does. */
    notices=0;assert(!deliver(SDL_SCANCODE_X,0) && running && notices==1 && strstr(notice,"Ctrl to walk"));
    e=(SDL_Event){.type=SDL_EVENT_KEY_DOWN,.key={SDL_SCANCODE_X,0,true,0}};assert(handle_event(&e) && running && notices==1);
    e.type=SDL_EVENT_KEY_UP;assert(handle_event(&e));
    assert(!deliver(SDL_SCANCODE_X,0) && !running && strstr(notice,"Ctrl to run"));
    mods=SDL_KMOD_NUM;running=online=true;assert(!deliver(SDL_SCANCODE_X,0) && !running && strstr(notice,"Num Lock"));
    mods=0;online=false;
    /* Aiming follows its bindings while held. */
    state[SDL_SCANCODE_COMMA]=true;assert(modern_aim_key(0) && !modern_aim_key(1));
    mods=SDL_KMOD_SHIFT;assert(modern_aim_key(0));mods=0;
    key_binding[KB_AIM_HEAD]=SDL_SCANCODE_Z;assert(!modern_aim_key(0));
    state[SDL_SCANCODE_Z]=true;assert(modern_aim_key(0));typing=true;assert(!modern_aim_key(0));typing=false;
    key_binding[KB_AIM_HEAD]=0;assert(!modern_aim_key(0));
    memset(state,0,sizeof(state));
    /* The combat log key acts once per press and never reaches the engine. */
    memcpy(key_binding,key_defaults,sizeof(key_binding));log_toggles=0;
    for(int turn=0;turn<2;turn++) {
        active=turn;assert(!deliver(SDL_SCANCODE_B,0) && log_toggles==turn+1 && pending_action==-1);
    }
    active=false;
    e=(SDL_Event){.type=SDL_EVENT_KEY_DOWN,.key={SDL_SCANCODE_B,0,true,0}};assert(handle_event(&e) && log_toggles==2);
    e.type=SDL_EVENT_KEY_UP;assert(handle_event(&e));
    typing=true;assert(deliver(SDL_SCANCODE_B,0)==SDL_SCANCODE_B && log_toggles==2);typing=false;
    menu=true;assert(deliver(SDL_SCANCODE_B,0)==SDL_SCANCODE_B && log_toggles==2);menu=false;
    key_binding[KB_LOG]=0;assert(deliver(SDL_SCANCODE_B,0)==SDL_SCANCODE_B && log_toggles==2);
    force_attack();
    orders();slots();fate();members();alt_key();
    memcpy(key_binding,key_defaults,sizeof(key_binding));
}
int main(void){
    memcpy(key_binding,key_defaults,sizeof(key_binding));
    gamepad_consumed=true;
    assert(press(SDL_SCANCODE_R,0) && pending_action==-1);
    gamepad_consumed=false;
    assert(press(SDL_SCANCODE_W,0) && follow_walk_taps==0);
    follow_camera=true;
    SDL_Event toggle={.type=SDL_EVENT_KEY_DOWN,.key={SDL_SCANCODE_U,0,false}};
    button_count=4;pressed_action=300;party_menu_obj=42;party_capture=true;
    assert(handle_event(&toggle) && hud_hidden && redraws==1 && follow_camera);
    assert(!button_count && pressed_action==-1 && !party_menu_obj && !party_capture && click_captured);
    toggle.key.repeat=true;
    assert(handle_event(&toggle) && hud_hidden && redraws==1);
    toggle.type=SDL_EVENT_KEY_UP;
    assert(handle_event(&toggle) && hud_hidden);
    assert(press(SDL_SCANCODE_1,0) && pending_action==300 && hud_hidden);
    panel=true;assert(press(SDL_SCANCODE_U,0) && hud_hidden);panel=false;
    mode=INTGAME_MODE_DIALOG;assert(press(SDL_SCANCODE_U,0) && hud_hidden);mode=0;
    typing=true;assert(!press(SDL_SCANCODE_U,0) && hud_hidden);typing=false;
    assert(!press(SDL_SCANCODE_U,SDL_KMOD_CTRL) && hud_hidden);
    key_binding[KB_HUD]=SDL_SCANCODE_N|KEY_SHIFT;
    assert(!press(SDL_SCANCODE_U,0) && hud_hidden);
    assert(press(SDL_SCANCODE_N,SDL_KMOD_SHIFT) && !hud_hidden && redraws==2 && follow_camera);
    key_binding[KB_HUD]=SDL_SCANCODE_U;
    assert(press(SDL_SCANCODE_W,0) && follow_walk_taps==1);
    follow_walk_taps=0;
    assert(press(SDL_SCANCODE_R,0) && pending_action==7);
    assert(press(SDL_SCANCODE_L,0) && pending_action==0);
    assert(press(SDL_SCANCODE_G,0) && pending_action==3);
    assert(press(SDL_SCANCODE_M,0) && pending_action==6);
    assert(press(SDL_SCANCODE_H,0) && pending_action==9);
    assert(press(SDL_SCANCODE_H,1) && pending_action==951);
    assert(press(SDL_SCANCODE_A,1) && pending_action==952);
    assert(press(SDL_SCANCODE_1,0) && pending_action==300);
    assert(press(SDL_SCANCODE_1,SDL_KMOD_SHIFT) && pending_action==310);
    assert(press(SDL_SCANCODE_0,SDL_KMOD_SHIFT) && pending_action==319);
    assert(!press(SDL_SCANCODE_COMMA,0));
    assert(!press(SDL_SCANCODE_PERIOD,0));
    assert(!press(SDL_SCANCODE_SLASH,0));
    /* Party selection: physical keys, one action per press, never from a panel or text field. */
    assert(press(SDL_SCANCODE_LEFTBRACKET,0) && pending_action==1113);
    assert(press(SDL_SCANCODE_RIGHTBRACKET,0) && pending_action==1114);
    SDL_Event hold={.type=SDL_EVENT_KEY_DOWN,.key={SDL_SCANCODE_RIGHTBRACKET,0,false}};
    assert(handle_event(&hold));pending_action=-1;hold.key.repeat=true;
    assert(handle_event(&hold) && pending_action==-1);
    hold.type=SDL_EVENT_KEY_UP;assert(handle_event(&hold) && pending_action==-1);
    for(int id=KB_PARTY_PREVIOUS;id<=KB_PARTY_NEXT;id++){
        int key=key_binding[id];
        panel=true;assert(press(key,0) && pending_action==-1);panel=false;
        mode=INTGAME_MODE_DIALOG;assert(press(key,0) && pending_action==-1);mode=0;
        typing=true;assert(!press(key,0) && pending_action==-1);typing=false;
        /* With a modifier, the engine's developer shortcuts on the bracket keys still get the event. */
        assert(!press(key,SDL_KMOD_CTRL) && !press(key,SDL_KMOD_ALT) && !press(key,SDL_KMOD_SHIFT));
        /* Those shortcuts act on release. */
        SDL_Event release={.type=SDL_EVENT_KEY_UP,.key={key,SDL_KMOD_CTRL,false}};
        assert(!handle_event(&release) && pending_action==-1);
    }
    key_binding[KB_PARTY_NEXT]=SDL_SCANCODE_N;key_binding[KB_PARTY_PREVIOUS]=SDL_SCANCODE_N|KEY_SHIFT;
    assert(press(SDL_SCANCODE_N,0) && pending_action==1114);
    assert(press(SDL_SCANCODE_N,SDL_KMOD_SHIFT) && pending_action==1113);
    assert(!press(SDL_SCANCODE_RIGHTBRACKET,0) && pending_action==-1);
    memcpy(key_binding,key_defaults,sizeof(key_binding));
    active=true;
    assert(press(SDL_SCANCODE_U,0) && hud_hidden && pending_action==-1);
    assert(press(SDL_SCANCODE_U,0) && !hud_hidden && pending_action==-1);
    assert(press(SDL_SCANCODE_W,0) && follow_walk_taps==0);
    assert(press(SDL_SCANCODE_R,0) && pending_action==7);
    assert(press(SDL_SCANCODE_SPACE,0) && pending_action==1112);
    assert(press(SDL_SCANCODE_E,0) && pending_action==1100);
    assert(tactical_pressed_actor==42);
    panel=true;assert(press(SDL_SCANCODE_R,0) && pending_action==-1);panel=false;
    mode=INTGAME_MODE_DIALOG;assert(press(SDL_SCANCODE_R,0) && pending_action==-1);mode=0;
    typing=true;assert(!press(SDL_SCANCODE_R,0) && pending_action==-1);typing=false;
    assert(!press(SDL_SCANCODE_R,SDL_KMOD_CTRL) && pending_action==-1);
    key_binding[KB_COMBAT]=SDL_SCANCODE_E|KEY_SHIFT;
    assert(press(SDL_SCANCODE_E,1) && pending_action==7);
    assert(press(SDL_SCANCODE_E,0) && pending_action==1100);
    assert(press(SDL_SCANCODE_R,0) && pending_action==-1);
    key_binding[KB_COMBAT]=0;
    assert(press(SDL_SCANCODE_R,0) && pending_action==-1);
    memcpy(key_binding,key_defaults,sizeof(key_binding));
    SDL_Event e={.type=SDL_EVENT_KEY_DOWN,.key={SDL_SCANCODE_R,0,false}};
    assert(handle_event(&e) && pending_action==7);pending_action=-1;
    e.key.repeat=true;e.key.mod=SDL_KMOD_SHIFT;
    assert(handle_event(&e) && pending_action==-1);
    e.type=SDL_EVENT_KEY_UP;assert(handle_event(&e) && pending_action==-1);
    key_binding[KB_MODE]=SDL_SCANCODE_R|KEY_SHIFT;
    assert(press(SDL_SCANCODE_SPACE,0) && pending_action==-1);
    assert(press(SDL_SCANCODE_R,SDL_KMOD_SHIFT) && pending_action==1112);
    commands();
}
'''
# The engine's own screenshot poll reads the physical key and ignores the bindings.
assert 'tig_video_screenshot_set_settings' not in (root / 'source/src/main.c').read_text()

# Every Alt click must follow the binding.
for name in ('intgame.c', 'spell_ui.c', 'follower_ui.c'):
    engine = (root / 'source/src/ui' / name).read_text()
    engine = re.sub(r'combat_log_object_attack\(.*?;', '', engine, flags=re.S)  # Logs the physical keys.
    assert 'SDL_KMOD_ALT' not in engine and 'SDL_KMOD_LALT' not in engine and 'SDL_SCANCODE_LALT' not in engine, name

with tempfile.TemporaryDirectory(prefix='arcanum-combat-binding-') as directory:
    path = Path(directory)
    (path / 'test.c').write_text(code)
    subprocess.run([*shlex.split(os.environ.get('CC', 'cc')), '-std=c17', '-Wall', '-Wextra',
                    '-Wno-unused-variable', '-Wno-unused-function', str(path / 'test.c'), '-o', str(path / 'test')], check=True)
    subprocess.run([str(path / 'test')], check=True)
print('PASS: original actions, movement exceptions, rebinding, native Space, modifiers, panels, held-key release, force attack, engine commands, party orders, quick slots, fate, inventory members and Alt attack')
