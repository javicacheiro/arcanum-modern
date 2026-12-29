#!/usr/bin/env python3
"""Log window: wrapping, input, entries, filters, capacity, speed and session reset."""
from pathlib import Path
import os
import shlex
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
ui = root / 'source/src/ui'
game = root / 'source/src/game'
combat = (ui / 'modern_combat.inc').read_text()
modern = (ui / 'modern_ui.c').read_text()
bar = (ui / 'modern_bottom_bar.inc').read_text()


def cut(source, start, end):
    begin = source.index(start)
    return source[begin:source.index(end, begin)]


log_states = cut(modern, 'enum { LOG_ALL', '\n\n').split('static SDL_FRect')[0]
menu_paragraph = '{return menu_paragraph_aligned(text,rect,offset,color,false);}\n'
paragraph = 'static int text_paragraph(int font,float line_height,const char* text,SDL_FRect rect,int offset,SDL_Color color,' + cut(modern, 'bool align_center)\n{\n    int row=0', menu_paragraph) + menu_paragraph
lines = '\n'.join(line for line in modern.splitlines() if line.startswith('static float text_line_height('))
storage = 'static bool tactical_log_open;'
entries = (ui / 'modern_log.inc').read_text() + cut(combat, '/* The history belongs to one game session. */', 'void modern_combat_rejected(')
panel = cut(combat, 'static SDL_FRect tactical_log_rect(', 'static void tactical_portraits_clear(')
bar_rect = '\n'.join(line for line in bar.splitlines() if line.startswith('#define BOTTOM_BAR_')) + '\n' + cut(
    bar, 'static SDL_FRect bottom_bar_rect(', 'static SDL_FRect bottom_bar_message_rect(')

code = r'''
#define _POSIX_C_SOURCE 200809L
#include <assert.h>
#include <limits.h>
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#define BUTTON_FONT 0
#define SDL_strdup strdup
#define SDL_free free
#define SDL_max(a,b) ((a)>(b)?(a):(b))
#define SDL_min(a,b) ((a)<(b)?(a):(b))
#define SDL_clamp(v,a,b) ((v)<(a)?(a):(v)>(b)?(b):(v))
#define OBJ_HANDLE_NULL 0
typedef uint64_t Uint64;
typedef struct {float x,y,w,h;} SDL_FRect;
typedef struct {unsigned char r,g,b,a;} SDL_Color;
enum {SDL_EVENT_MOUSE_WHEEL=1,SDL_EVENT_MOUSE_BUTTON_DOWN,TC_LOG};
typedef struct {int type;struct {float y;} wheel;} SDL_Event;
static const SDL_Color GOLD={1,0,0,0},MUTED={3,0,0,0};
''' + (ui / 'modern_glyphs.h').read_text() + r'''
static struct {struct {float xadvance;} glyphs[GLYPH_COUNT];float density;} fonts[2];
static int text_scale=100;
static float canvas_w,canvas_h=900,mouse_x,mouse_y;
static bool enabled=true,turn_based,realtime;
static int saves;
static bool combat_turn_based_is_active(void){return turn_based;}
static bool tactical_active(void){return turn_based;}
static bool combat_realtime_active(void){return realtime;}
static void save_settings(void){saves++;}
static const char* tactical_text(int id){assert(id==TC_LOG);return "Log";}
static const char* labels[3]={"All","Conversations","Combat"};
static const char* tr(const char* fr,const char* en){(void)fr;return !strcmp(en,"All")?labels[0]:!strcmp(en,"Conversations")?labels[1]:labels[2];}
static bool inside(SDL_FRect r,float x,float y){return x>=r.x&&x<r.x+r.w&&y>=r.y&&y<r.y+r.h;}
static size_t SDL_utf8strlcpy(char* d,const char* s,size_t n){
    size_t i=strlen(s);if(i>=n){i=n-1;while(i && ((unsigned char)s[i]&0xC0)==0x80)i--;}
    memcpy(d,s,i);d[i]=0;return i;
}
static int64_t player_get_local_pc_obj(void){return 1;}
static bool obj_handle_is_valid(int64_t o){return o>0;}
static void object_examine_display(int64_t o,int64_t v,char* out,size_t n){(void)v;snprintf(out,n,"%s",o==1?"Hero":"Wolf");}
static void from_game(const char* s,char* d,size_t n){snprintf(d,n,"%s",s);}
static const char* character_text(int id){return id==12?"Damage":id==106?"Health":id==107?"Fatigue":id==15?"Poison":"?";}
static struct {SDL_FRect rect;int action;bool enabled;} buttons[16];static int button_count;
static float text_measure(int f,const char* s);
#define button_text_bounds(f,s) ((SDL_FRect){0,0,text_measure(f,s),0})
/* No label of the log may be cut short; single symbols are drawn as icons. */
static void fits(const char* s,float width){if(strlen(s)>2)assert(text_measure(0,s)<=width+.01f);}
static void button(SDL_FRect r,int action,const char* label,int icon,bool active,bool available)
{(void)icon;(void)active;fits(label,r.w-16);buttons[button_count].rect=r;buttons[button_count].action=action;buttons[button_count++].enabled=available;}
static float render_scale=1.5f,smallest_label;
static void* renderer;
static void SDL_GetRenderScale(void* r,float* x,float* y){(void)r;*x=*y=render_scale;}
static void SDL_SetRenderScale(void* r,float x,float y){(void)r;assert(x==y && x>0);render_scale=x;}
static SDL_Color menu_control_color(SDL_FRect r,bool selected,bool available){(void)r;(void)selected;(void)available;return GOLD;}
static bool button_label(int f,const char* s,SDL_FRect r,bool c,SDL_Color k)
{(void)f;(void)c;(void)k;assert(r.w>20);fits(s,r.w);smallest_label=fminf(smallest_label,render_scale/1.5f);return true;}
static void hud_panel(SDL_FRect r){assert(r.w>0);}
static struct {float x,y,w,h;} marks[256];static int mark_count,rules;static float rule_y;
static void fill(SDL_FRect r,SDL_Color c){(void)c;marks[mark_count].x=r.x;marks[mark_count].y=r.y;marks[mark_count].w=r.w;marks[mark_count++].h=r.h;}
static void rule(float x,float y,float w,SDL_Color c){(void)x;(void)w;(void)c;rules++;rule_y=y;}
static struct {char text[256];float x,y;SDL_Color c;} drawn[256];static int drawn_count;
static float text_measure(int f,const char* s){(void)f;return strlen(s)*10*text_scale/100.f;}
static void text_draw(int f,const char* s,float x,float y,SDL_Color c){
    (void)f;drawn[drawn_count].c=c;snprintf(drawn[drawn_count].text,256,"%s",s);drawn[drawn_count].x=x;drawn[drawn_count++].y=y;
}
''' + log_states + lines + '\n' + paragraph + bar_rect + storage + entries + panel + r'''
static void draw(void){smallest_label=1;button_count=drawn_count=mark_count=rules=0;draw_tactical_log();}
static SDL_FRect find(int action){
    for(int i=0;i<button_count;i++)if(buttons[i].action==action)return buttons[i].rect;
    return (SDL_FRect){0};
}
static bool available(int action){
    for(int i=0;i<button_count;i++)if(buttons[i].action==action)return buttons[i].enabled;
    return false;
}
static void scale_text(int scale){
    text_scale=scale;fonts[1].density=1;
    for(int i=0;i<GLYPH_COUNT;i++)fonts[1].glyphs[i].xadvance=10*scale/100.f;
}
static const char* last(void){return log_entry(log_count-1)->text;}
static void fresh(void){
    modern_combat_log_reset();turn_based=realtime=false;
    tactical_log_filter=LOG_ALL;saves=0;
}

static void contents(void){
    /* Same entries in both modes, none outside combat. */
    for(int mode=0;mode<3;mode++) {
        fresh();turn_based=mode==1;realtime=mode==2;
        modern_combat_log(1,"Dodge!");modern_combat_event(1,2,"You succeed.");modern_combat_damage(2,15,7,0);
        assert(log_count==(mode?3:0));
        if(!mode)continue;
        assert(!strcmp(log_entry(0)->text,"Hero : Dodge!") && !strcmp(log_entry(1)->text,"Hero -> Wolf : You succeed."));
        assert(!strcmp(last(),"Wolf : Damage: 15 Health, 7 Fatigue"));
        modern_combat_damage(2,0,0,0);assert(!strcmp(last(),"Wolf : Damage: 0 Health"));
        modern_combat_damage(2,0,4,0);assert(!strcmp(last(),"Wolf : Damage: 4 Fatigue"));
        modern_combat_damage(2,3,0,9);assert(!strcmp(last(),"Wolf : Damage: 3 Health, 9 Poison"));
        enabled=false;modern_combat_damage(2,3,0,0);assert(log_count==6);enabled=true;
    }
    /* A new game or a loaded save starts empty. */
    modern_combat_log_reset();realtime=false;draw();
    assert(!log_count && !tactical_log_open && !button_count && !drawn_count);
}

static void window_(void){
    fresh();canvas_w=1600;scale_text(100);
    /* In turns the fight's own bar has the button; otherwise it appears with the first line. */
    turn_based=true;modern_combat_log(1,"Dodge!");draw();assert(!button_count);
    turn_based=false;draw();assert(button_count==1 && find(1106).w==190);
    SDL_FRect strip=find(1106);assert(tactical_log_region(strip.x+5,strip.y+5) && !tactical_log_region(strip.x+5,strip.y-50));
    /* The window keeps its place and size at every text size, and shows as many lines as fit. */
    turn_based=true;for(int i=0;i<40;i++)modern_combat_event(1,2,"You fail. | To Hit: 12% (57 > 12)");
    tactical_log_open=true;
    for(int scale=75;scale<=150;scale+=25) {
        scale_text(scale);draw();SDL_FRect r=tactical_log_rect();
        assert(r.h==318 && button_count==6 && available(1107) && !available(1108));
        assert(drawn_count-1==(int)((r.h-tactical_log_header()-10+.5f)/text_line_height()) && drawn_count>6);
        assert(find(1117).x+find(1117).w<find(1107).x && find(1115).y+find(1115).h<=r.y+tactical_log_header());
    }
    /* A loaded save closes it with its contents. */
    modern_combat_log_reset();turn_based=false;draw();assert(!button_count);
    scale_text(100);
}

static void input(void){
    fresh();turn_based=true;canvas_w=1600;scale_text(100);tactical_log_open=true;
    char text[600];
    for(int i=0;i<30;i++){snprintf(text,sizeof(text),"entry %d with enough words that it needs to wrap over several rows here, because this window is wide and it takes a long line to fill one",i);modern_combat_log(1,text);}
    draw();SDL_FRect r=tactical_log_rect();
    /* Every row lies inside the window, one line apart, below the title and the filters. */
    for(int i=1;i<drawn_count;i++) {
        assert(drawn[i].x==r.x+23 && drawn[i].x+text_measure(1,drawn[i].text)<=r.x+r.w-11);
        assert(drawn[i].y>=r.y+tactical_log_header() && drawn[i].y+27<=r.y+r.h-9);
        for(int j=1;j<i;j++)assert(fabsf(drawn[i].y-drawn[j].y)>26.9f);
    }
    mouse_x=r.x+20;mouse_y=r.y+100;
    SDL_Event wheel={SDL_EVENT_MOUSE_WHEEL,{1}},click={SDL_EVENT_MOUSE_BUTTON_DOWN,{0}};
    assert(tactical_log_region(mouse_x,mouse_y) && tactical_log_event(&wheel) && tactical_log_scroll==2);
    assert(!tactical_log_event(&click));
    /* New entries leave the rows being read where they are. */
    draw();char before[256];strcpy(before,drawn[1].text);float y=drawn[1].y;
    modern_combat_log(1,"a new entry");draw();
    assert(!strcmp(before,drawn[1].text) && drawn[1].y==y && tactical_log_scroll==3);
    tactical_log_move(100000);draw();
    bool first=false;for(int i=0;i<drawn_count;i++)if(strstr(drawn[i].text,"entry 0 "))first=true;
    assert(first && !available(1107) && available(1108));
    wheel.wheel.y=-1;tactical_log_move(-100000);assert(tactical_log_event(&wheel) && !tactical_log_scroll);
    /* The world keeps its wheel elsewhere and once the window is closed. */
    mouse_x=r.x-5;assert(!tactical_log_event(&wheel) && !tactical_log_region(mouse_x,mouse_y));
    mouse_x=r.x+20;tactical_log_open=false;assert(!tactical_log_event(&wheel) && !tactical_log_region(mouse_x,mouse_y));
}

static bool shown(const char* s){for(int i=0;i<drawn_count;i++)if(strstr(drawn[i].text,s))return true;return false;}
static void conversation(void){
    fresh();canvas_w=1600;scale_text(100);
    /* A conversation brings the button and never opens the log. */
    modern_conversation_begin();modern_conversation_line(2,"Halt!",NULL,false);modern_conversation_line(1,"Why?","Pourquoi ?",true);
    draw();assert(log_count==2 && button_count==1 && !drawn_count && !saves);
    assert(!strcmp(log_entry(0)->text,"Wolf : Halt!") && !strcmp(last(),"Hero : Pourquoi ?"));
    assert(log_entry(0)->start && !log_entry(1)->start);
    modern_conversation_line(2,"  ",NULL,false);modern_conversation_line(0,"Nobody",NULL,false);assert(log_count==2);
    turn_based=true;modern_combat_event(1,2,"You succeed.");turn_based=false;
    modern_conversation_begin();modern_conversation_line(2,"Again?",NULL,false);
    tactical_log_open=true;draw();
    /* Names in their own colour, a bar beside answers, a mark before fights and a rule between conversations. */
    SDL_FRect r=tactical_log_rect();float left[4]={0,16,11,0};
    const char* start[]={"Wolf : Halt!","Hero : Pourquoi ?","Hero -> Wolf","Wolf : Again?"};
    int seen=0;SDL_Color colors[4]={0};
    for(int i=0;i<drawn_count;i++)for(int k=0;k<4;k++)if(!strncmp(drawn[i].text,start[k],strlen(start[k]))) {
        assert(drawn[i].x==r.x+12+left[k]);colors[k]=drawn[i].c;seen++;
        if(k!=2)assert(!strcmp(drawn[i+1].text,k==1?"Hero":"Wolf") && !memcmp(&drawn[i+1].c,&GOLD,sizeof(GOLD)) && drawn[i+1].x==drawn[i].x && drawn[i+1].y==drawn[i].y);
        if(k==3)assert(rules==1 && fabsf(rule_y-drawn[i].y)<2);
    }
    assert(seen==4 && mark_count==2 && marks[0].w==marks[0].h+0 && marks[1].h>2*marks[1].w);
    assert(memcmp(&colors[0],&colors[1],sizeof(GOLD)) && memcmp(&colors[0],&colors[2],sizeof(GOLD)) && memcmp(&colors[1],&colors[2],sizeof(GOLD)));
    /* Each filter shows its own entries, in order, and is remembered. */
    saves=0;tactical_log_show(LOG_CONVERSATIONS);draw();assert(saves==1 && shown("Halt!") && shown("Again?") && !shown("succeed"));
    tactical_log_show(LOG_COMBAT);draw();assert(shown("Hero -> Wolf") && !shown("Halt!") && !rules);
    int rows=log_shown_rows;modern_conversation_line(2,"Hidden",NULL,false);assert(log_shown_rows==rows);
    tactical_log_show(LOG_ALL);
    /* Reading older lines is not disturbed by lines of any kind. */
    for(int i=0;i<40;i++)modern_conversation_line(2,"A longer line that surely wraps over some rows of the log",NULL,false);
    tactical_log_move(7);draw();char first[256];strcpy(first,drawn[1].text);float y=drawn[1].y;
    modern_conversation_line(1,"Another long answer that also needs some rows of the log",NULL,true);
    draw();assert(!strcmp(first,drawn[1].text) && y==drawn[1].y);
    tactical_log_move(-100000);modern_conversation_line(2,"Newest",NULL,false);draw();assert(shown("Newest"));
    modern_combat_log_reset();draw();assert(!log_count && !log_bytes && !log_shown_rows && !button_count);
}

static void filters(void){
    /* The filters fit between the title and the arrows, long translations and large text included. */
    const char* longest[]={"Alles anzeigen","Unterhaltungen","Kampfhandlungen"};
    const float canvases[]={1200,1492,1600};
    for(int size=0;size<2;size++)for(int scale=75;scale<=150;scale+=25)for(int screen=0;screen<3;screen++) {
        fresh();turn_based=tactical_log_open=true;canvas_w=canvases[screen];scale_text(scale);
        if(size)for(int i=0;i<3;i++)labels[i]=longest[i];
        draw();SDL_FRect r=tactical_log_rect(),a=find(1115),b=find(1116),c=find(1117);
        assert(a.x>=r.x+9 && b.x>=a.x+a.w+4 && c.x>=b.x+b.w+4 && c.x+c.w<find(1107).x);
        assert(a.w>40 && b.w>a.w-1 && a.y>r.y && a.y+a.h<=r.y+tactical_log_header() && a.h>=24);
        assert(render_scale==1.5f);
        if(!size && scale<=100 && !screen)assert(smallest_label==1 && b.w>=text_measure(0,labels[1])+22);
    }
    labels[0]="All";labels[1]="Conversations";labels[2]="Combat";
}

static double seconds(clock_t from){return (double)(clock()-from)/CLOCKS_PER_SEC;}
static void capacity(void){
    fresh();canvas_w=1200;scale_text(100);
    char text[400];
    for(int i=0;i<LOG_CAPACITY+500;i++) {
        snprintf(text,sizeof(text),"%d says something of a usual length, with a second sentence after the first one. And a third.",i);
        modern_conversation_line(1+i%2,text,NULL,i%2);
    }
    assert(log_count==LOG_CAPACITY && !strncmp(log_entry(0)->text,"Hero : 500 ",11) && log_bytes<2*1024*1024);
    tactical_log_open=true;
    clock_t from=clock();draw();double first=seconds(from);
    int total=0;for(int i=0;i<log_count;i++)total+=log_entry(i)->rows;
    assert(total==log_shown_rows && log_shown_rows>LOG_CAPACITY);
    /* Later frames draw what is visible and wrap nothing else, wherever they are scrolled. */
    tactical_log_move(1<<30);from=clock();
    for(int i=0;i<200;i++)draw();
    double frame=seconds(from)/200;
    assert(shown("500 says") && frame*20<first+.02);
    printf("Full log: %d entries, %d KB of text; wrapping all %.1f ms, one frame %.3f ms\n",log_count,log_bytes/1024,first*1e3,frame*1e3);
    /* Dropping the oldest keeps the count of rows right. */
    for(int i=0;i<50;i++)modern_conversation_line(2,"Short",NULL,false);
    total=0;for(int i=0;i<log_count;i++)total+=log_entry(i)->rows;
    draw();assert(log_count==LOG_CAPACITY && total==log_shown_rows);
    /* One entry stays whole; only its storage is bounded, at a character. */
    static char accents[2*LOG_ENTRY_LIMIT];for(int i=0;i<LOG_ENTRY_LIMIT-1;i++){accents[2*i]=(char)0xc3;accents[2*i+1]=(char)0xa9;}
    log_append(LOG_ENTRY_COMBAT,"",accents);assert(strlen(last())==LOG_ENTRY_LIMIT-2);
    log_append(LOG_ENTRY_NPC,"x",accents);assert(strlen(last())==LOG_ENTRY_LIMIT-2);
    /* Unusually long texts reach the memory limit first. */
    static char big[LOG_ENTRY_LIMIT];memset(big,'x',sizeof(big)-20);
    for(int i=0;i<1000;i++)modern_conversation_line(2,big,NULL,false);
    assert(log_bytes<=LOG_TEXT_LIMIT && log_count<LOG_CAPACITY && !strncmp(last(),"Wolf : xxx",10));
    modern_combat_log_reset();assert(!log_bytes);
}

int main(void){
    scale_text(100);canvas_w=1600;
    contents();window_();input();conversation();filters();capacity();
    puts("PASS: log window, wrapping, scrolling, input, entries, filters, capacity and reset");
}
'''
with tempfile.TemporaryDirectory(prefix='arcanum-combat-log-') as folder:
    path = Path(folder)
    (path / 'test.c').write_text(code)
    subprocess.run([*shlex.split(os.environ.get('CC', 'cc')), '-std=c17', '-Wall', '-Wextra', '-Werror',
                    '-Wno-format-truncation', str(path / 'test.c'), '-lm', '-o', str(path / 'test')], check=True)
    subprocess.run([str(path / 'test')], check=True)

# Clicks over the log are HUD clicks, and the log sees the wheel before the zoom.
assert 'if(tactical_log_region(x,y))return true;' in cut(modern, 'static bool hud_region(float x,float y)\n{', '\n}')
events = cut(modern, 'static bool handle_ui_event(SDL_Event* event)\n{', '\n}')
assert events.index('tactical_log_event(event)') < events.index('world_zoom_event(event)')
assert 'if(action>=1115 && action<=1117){tactical_log_show(action-1115);return true;}' in combat

# A new game and a loaded save both clear the history.
gamelib = (game / 'gamelib.c').read_text()
for name in ('void gamelib_reset(void)', 'static bool gamelib_load_internal(const char* name, bool* recovered_progression)'):
    assert 'modern_combat_log_reset();' in cut(gamelib, '\n' + name, '\n}\n'), name

# Floaters are logged once: amounts through the damage entry at every floater
# level, other texts through tf_add.
tf = (game / 'tf.c').read_text()
assert 'modern_combat_log(obj, str);' in cut(tf, 'void tf_add(', '\n}\n')
assert 'modern_combat_log' not in cut(tf, 'void tf_add_unlogged(', '\n}\n')
engine = (game / 'combat.c').read_text()
assert engine.count('modern_combat_damage(') == 3
for block in engine.split('if (tf_level_get() == TF_LEVEL_VERBOSE')[1:]:
    assert 'tf_add_unlogged(' in block[:block.index('}')]
print('PASS: input routing, session reset and single logging of verbose floaters')
