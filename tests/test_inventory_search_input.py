#!/usr/bin/env python3
"""A search must not swallow item assignment or the following SDL text event."""
from pathlib import Path
import os, shlex, subprocess, tempfile
root=Path(__file__).resolve().parents[1]
s=(root/'source/src/ui/modern_panels.inc').read_text()
a=s.index('static bool inventory_search_event(');body=s[a:s.index('\n}',a)+2]
code=r'''
#include <assert.h>
#include <stdbool.h>
#include <string.h>
#include <stdio.h>
enum {SDL_EVENT_KEY_DOWN,SDL_EVENT_KEY_UP,SDL_EVENT_TEXT_INPUT,SDL_EVENT_MOUSE_BUTTON_DOWN};
enum {SDL_SCANCODE_1=30,SDL_SCANCODE_0=39,SDL_SCANCODE_ESCAPE=41,SDL_SCANCODE_RETURN,SDL_SCANCODE_BACKSPACE,SDL_SCANCODE_TAB,KEY_Z=29,KEY_F5=62,KEY_F6};
#define HOTKEY_NONE 0
typedef struct {int type;struct {int scancode;bool repeat;int mod;} key;struct {const char* text;} text;} SDL_Event;
typedef struct {int type;} QuickBinding;
static bool inventory_searching;static float mouse_x,mouse_y;
static int hovered,bindings,action=2400;static char query[80];
static QuickBinding binding_hover(void){return (QuickBinding){hovered};}
/* Slot 1 on its digit, slot 2 on Z, slot 3 on F5. The next character is on Tab or, once rebound, F6 or Z. */
static int next_key=SDL_SCANCODE_TAB;
static bool key_is_digit(int key){return key>=SDL_SCANCODE_1&&key<=SDL_SCANCODE_0;}
static bool key_types_text(int key){return key<58;}
static int key_slot(int key,int mods){(void)mods;return key==SDL_SCANCODE_1?0:key==KEY_Z?1:key==KEY_F5?2:-1;}
static int key_member_step(const SDL_Event* e){return e->key.scancode==next_key;}
static bool binding_event(SDL_Event* e){(void)e;bindings++;return true;}
static void inventory_search_focus(bool on){inventory_searching=on;}
static int hit(float x,float y){(void)x;(void)y;return action;}
static void inventory_query_edit(const char* s,bool backspace){if(backspace){if(*query)query[strlen(query)-1]=0;}else strcat(query,s);}
'''+body+r'''
int main(void){
 SDL_Event key={.type=SDL_EVENT_KEY_DOWN,.key={SDL_SCANCODE_1,false}};
 SDL_Event text={.type=SDL_EVENT_TEXT_INPUT,.text={"&"}};
 inventory_searching=true;strcpy(query,"potion");hovered=1;
 assert(inventory_search_event(&key));assert(bindings==1&&!inventory_searching);
 assert(!inventory_search_event(&text));assert(!strcmp(query,"potion"));
 key.key.repeat=true;assert(!inventory_search_event(&key));assert(bindings==1);
 key.type=SDL_EVENT_KEY_UP;assert(!inventory_search_event(&key));
 inventory_searching=true;hovered=0;key.type=SDL_EVENT_KEY_DOWN;key.key.repeat=false;
 assert(inventory_search_event(&key));text.text.text="2";assert(inventory_search_event(&text));assert(!strcmp(query,"potion2")&&bindings==1);
 key.key.scancode=SDL_SCANCODE_BACKSPACE;inventory_search_event(&key);assert(!strcmp(query,"potion"));
 SDL_Event click={.type=SDL_EVENT_MOUSE_BUTTON_DOWN};inventory_search_event(&click);assert(inventory_searching);
 action=-1;inventory_search_event(&click);assert(!inventory_searching);
 inventory_searching=true;key.key.scancode=SDL_SCANCODE_ESCAPE;assert(inventory_search_event(&key));assert(!inventory_searching);
 inventory_searching=true;key.type=SDL_EVENT_KEY_DOWN;key.key.scancode=SDL_SCANCODE_TAB;
 assert(!inventory_search_event(&key) && !inventory_searching && !strcmp(query,"potion"));
 /* Rebound: Tab stays in the field, F6 leaves it, and a letter is still typed. */
 next_key=KEY_F6;inventory_searching=true;assert(inventory_search_event(&key) && inventory_searching);
 key.key.scancode=KEY_F6;assert(!inventory_search_event(&key) && !inventory_searching);
 next_key=KEY_Z;inventory_searching=true;key.key.scancode=KEY_Z;assert(inventory_search_event(&key) && inventory_searching);
 /* Over an item, digits and function keys assign a slot. Letters stay text. */
 hovered=1;bindings=0;assert(inventory_search_event(&key) && inventory_searching && !bindings);
 key.key.scancode=KEY_F5;assert(inventory_search_event(&key) && !inventory_searching && bindings==1);
 inventory_searching=true;key.key.scancode=SDL_SCANCODE_1+1;assert(inventory_search_event(&key) && inventory_searching && bindings==1);
 puts("PASS: Tab hand-over, hovered assignment, AZERTY text suppression, repeat/release, numeric search, backspace and click-outside focus");
}
'''
with tempfile.TemporaryDirectory(prefix='arcanum-search-input-') as folder:
 p=Path(folder);(p/'test.c').write_text(code)
 subprocess.run([*shlex.split(os.environ.get('CC','cc')),'-std=c17','-Wall','-Wextra','-Werror',str(p/'test.c'),'-o',str(p/'test')],check=True)
 subprocess.run([str(p/'test')],check=True)
