#!/usr/bin/env python3
"""Quick save and quick load in the pause menu: layout, availability and the game's own handler."""
from pathlib import Path
import os
import shlex
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1] / "source/src"
ui = (root / "ui/modern_ui.c").read_text(encoding="utf-8")
main = (root / "main.c").read_text(encoding="utf-8")


def function(signature):
    start = ui.index(signature + "\n{")
    return ui[start:ui.index("\n}\n", start) + 3]


# The game saves and loads on the key's release, whatever asked for it.
handler = main[main.index("if (!message.data.keyboard.pressed) {"):]
assert 0 < handler.index("case SDL_SCANCODE_F7:") < handler.index("case SDL_SCANCODE_F8:")
start = ui.index("    case PAUSE_QUICK_SAVE_ACTION:case PAUSE_QUICK_LOAD_ACTION:")
action = ui[start:ui.index("        break;\n", start) + 15]
assert "pause_quick_tick();" in function("void modern_ui_tick(void)")
windows = (root / "ui/modern_menu_windows.inc").read_text(encoding="utf-8")
state = ui[ui.index("enum { PAUSE_QUICK_SAVE_ACTION"):ui.index("static const char* pause_quick_label(")]

code = r"""
#include <assert.h>
#include <math.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#define SDL_min(a,b) ((a)<(b)?(a):(b))
typedef struct {float x,y,w,h;} SDL_FRect; typedef struct {int r,g,b,a;} SDL_Color;
typedef struct SDL_Texture SDL_Texture; typedef int MainMenuWindowType;
enum { MM_WINDOW_MAINMENU_IN_PLAY=1, MM_WINDOW_MAINMENU_IN_PLAY_LOCKED, MM_WINDOW_SINGLE_PLAYER, MM_WINDOW_SAVE_GAME, GOLD=0,
    SDL_SCANCODE_F7=64, SDL_SCANCODE_F8, SDLK_F7=100, SDLK_F8, TIG_MESSAGE_KEYBOARD=4 };
typedef struct {int button_handle,field_10;} MainMenuButtonInfo;
typedef struct {int num,num_buttons;MainMenuButtonInfo buttons[8];} MainMenuWindowInfo;
typedef struct {int type;struct {struct {int scancode,key;bool pressed;} keyboard;} data;} TigMessage;
static MainMenuWindowInfo info={.num=300,.num_buttons=5};
static bool tutorial_available,tutorial,active,ornate=true;static int continued,sent,scancode,key;static bool pressed_state;
static struct {SDL_FRect r;int action;bool enabled;} drawn[16];static int count;
static void menu_short_board(const char* title){(void)title;}
#define MENU_BOARD_LABEL 34
static float menu_board_label_width(void){return 300;}
static float menu_label_scale(const char* label,float size,float width){(void)size;(void)width;assert(*label);return label[0]=='Q'?.8f:1;}
static float smallest;
static bool ornate_menu_style(void){return ornate;}
static MainMenuWindowInfo* sub_5496C0(int t){(void)t;return &info;}
static SDL_FRect main_menu_bounds(void){return (SDL_FRect){0,0,1600,900};}
static const char* menu_text(int n){(void)n;return "x";}
static const char* tr(const char* f,const char* e){(void)f;return e;}
static void menu_board_button(SDL_FRect r,int a,const char* t,float size,bool e){assert(*t);smallest=size;drawn[count].r=r;drawn[count].action=a;drawn[count++].enabled=e;}
static void tig_button_is_hidden(int h,bool* hidden){(void)h;*hidden=false;}
static bool modern_tutorial_active(void){return tutorial;}
static bool mainmenu_ui_is_active(void){return active;}
static void modern_mainmenu_activate(int i){continued=i;active=false;}
static void tig_message_enqueue(TigMessage* m){assert(m->type==TIG_MESSAGE_KEYBOARD);sent++;scancode=m->data.keyboard.scancode;key=m->data.keyboard.key;pressed_state=m->data.keyboard.pressed;}
""" + state + windows[windows.index("static SDL_FRect menu_board_row("):windows.index("static void menu_board_button(")] + function("static const char* pause_quick_label(bool load)") + function("static SDL_FRect pause_board_row(int row)") + function("static bool draw_navigation_menu(MainMenuWindowType type)") \
    + function("static void pause_quick_tick(void)") + r"""
static void act(int type,int action)
{
    switch(action) {
""" + action + r"""
    }
}
int main(void)
{
    /* Continue, the two quick entries, then the menu as before, inside its frame and apart. */
    assert(draw_navigation_menu(MM_WINDOW_MAINMENU_IN_PLAY) && count==7);
    const int order[]={504,PAUSE_QUICK_SAVE_ACTION,PAUSE_QUICK_LOAD_ACTION,500,501,502,503};
    for(int i=0;i<7;i++) {
        assert(drawn[i].action==order[i] && drawn[i].enabled && drawn[i].r.x==drawn[0].r.x && drawn[i].r.h==drawn[0].r.h);
        if(i)assert(drawn[i].r.y>=drawn[i-1].r.y+drawn[i-1].r.h);
    }
    float unit=1600/1672.f;assert(smallest==.8f);
    /* Below the title's divider and above the lower frame of the board. */
    assert(drawn[0].r.y>=240*unit && drawn[6].r.y+drawn[6].r.h<=740*unit);
    count=0;tutorial=true;draw_navigation_menu(MM_WINDOW_MAINMENU_IN_PLAY);assert(!drawn[1].enabled && drawn[2].enabled);tutorial=false;
    /* Other menus, also the one of someone else's turn, are unchanged. */
    count=0;info.num_buttons=3;draw_navigation_menu(MM_WINDOW_MAINMENU_IN_PLAY_LOCKED);assert(count==3 && drawn[0].action==502);
    count=0;info.num_buttons=5;draw_navigation_menu(MM_WINDOW_SINGLE_PLAYER);assert(count==5 && drawn[1].action==501);
    /* The menu closes as with Continue; only then the game hears one key release. */
    for(int i=0;i<2;i++) {
        active=true;continued=-1;sent=0;act(MM_WINDOW_MAINMENU_IN_PLAY,i?PAUSE_QUICK_LOAD_ACTION:PAUSE_QUICK_SAVE_ACTION);
        assert(continued==4);active=true;pause_quick_tick();assert(!sent);
        active=false;pause_quick_tick();pause_quick_tick();
        assert(sent==1 && scancode==(i?SDL_SCANCODE_F8:SDL_SCANCODE_F7) && key==(i?SDLK_F8:SDLK_F7) && !pressed_state);
    }
    active=true;act(MM_WINDOW_MAINMENU_IN_PLAY_LOCKED,PAUSE_QUICK_SAVE_ACTION);assert(active && !pause_quick_key);
    puts("PASS: pause menu quick save and load");
}
"""
with tempfile.TemporaryDirectory(prefix="arcanum-pause-quick-") as folder:
    path = Path(folder)
    (path / "test.c").write_text(code, encoding="utf-8")
    subprocess.run([*shlex.split(os.environ.get("CC", "cc")), "-std=c17", "-Wall", "-Wextra", "-Werror", "-Wno-unused-parameter",
                    str(path / "test.c"), "-lm", "-o", str(path / "test")], check=True)
    subprocess.run([str(path / "test")], check=True)
