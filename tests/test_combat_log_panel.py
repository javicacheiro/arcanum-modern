#!/usr/bin/env python3
"""Combat log panel: sizes, placement, wrapping, input, entries in both modes and session reset."""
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


log_states = cut(modern, 'enum { LOG_NONE', '\ntypedef struct NativeFont')
menu_paragraph = '{return menu_paragraph_aligned(text,rect,offset,color,false);}\n'
paragraph = 'static int text_paragraph(int font,float line_height,const char* text,SDL_FRect rect,int offset,SDL_Color color,' + cut(modern, 'bool align_center)\n{\n    int row=0', menu_paragraph) + menu_paragraph
lines = '\n'.join(line for line in modern.splitlines() if line.startswith('static float text_line_height('))
storage = cut(combat, 'enum { TACTICAL_LOG_CAPACITY', 'static struct { int number; SDL_Texture* texture;')
entries = cut(combat, 'static int tactical_log_rows(int entry,float width);', 'void modern_combat_rejected(')
panel = cut(combat, '/* Rows of one entry in the given width', 'static void tactical_portraits_clear(')
bar_rect = '\n'.join(line for line in bar.splitlines() if line.startswith('#define BOTTOM_BAR_')) + '\n' + cut(
    bar, 'static SDL_FRect bottom_bar_rect(', 'static SDL_FRect bottom_bar_message_rect(')

code = r'''
#include <assert.h>
#include <limits.h>
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define SDL_max(a,b) ((a)>(b)?(a):(b))
#define SDL_min(a,b) ((a)<(b)?(a):(b))
#define SDL_clamp(v,a,b) ((v)<(a)?(a):(v)>(b)?(b):(v))
#define OBJ_HANDLE_NULL 0
typedef uint64_t Uint64;
typedef struct {float x,y,w,h;} SDL_FRect;
typedef struct {unsigned char r,g,b,a;} SDL_Color;
enum {SDL_EVENT_MOUSE_WHEEL=1,SDL_EVENT_MOUSE_BUTTON_DOWN,INTGAME_MODE_MAIN=0,INTGAME_MODE_DIALOG=10,TC_LOG};
typedef struct {int type;struct {float y;} wheel;} SDL_Event;
static const SDL_Color GOLD={1,0,0,0},MENU_IVORY={2,0,0,0},MUTED={3,0,0,0};
''' + (ui / 'modern_glyphs.h').read_text() + r'''
static struct {struct {float xadvance;} glyphs[GLYPH_COUNT];float density;} fonts[2];
static int text_scale=100;
static float canvas_w,canvas_h=900,mouse_x,mouse_y;
static bool enabled=true,hud=true,hud_hidden,journal,panel_open,turn_based,realtime;
static int game_mode,saves;
static Uint64 now=100000;
static bool native_panel(void){return panel_open;}
static int intgame_mode_get(void){return game_mode;}
static bool combat_turn_based_is_active(void){return turn_based;}
static bool combat_realtime_active(void){return realtime;}
static Uint64 SDL_GetTicks(void){return now;}
static void save_settings(void){saves++;}
static const char* tactical_text(int id){assert(id==TC_LOG);return "Combat log";}
static bool inside(SDL_FRect r,float x,float y){return x>=r.x&&x<r.x+r.w&&y>=r.y&&y<r.y+r.h;}
static size_t SDL_utf8strlcpy(char* d,const char* s,size_t n){return (size_t)snprintf(d,n,"%s",s);}
static int64_t player_get_local_pc_obj(void){return 1;}
static bool obj_handle_is_valid(int64_t o){return o>0;}
static void object_examine_display(int64_t o,int64_t v,char* out,size_t n){(void)v;snprintf(out,n,"%s",o==1?"Hero":"Wolf");}
static void from_game(const char* s,char* d,size_t n){snprintf(d,n,"%s",s);}
static const char* character_text(int id){return id==12?"Damage":id==106?"Health":id==107?"Fatigue":id==15?"Poison":"?";}
static struct {SDL_FRect rect;int action;bool enabled;} buttons[16];static int button_count;
static void button(SDL_FRect r,int action,const char* label,int icon,bool active,bool available)
{(void)label;(void)icon;(void)active;buttons[button_count].rect=r;buttons[button_count].action=action;buttons[button_count++].enabled=available;}
static bool button_label(int f,const char* s,SDL_FRect r,bool c,SDL_Color k){(void)f;(void)s;(void)c;(void)k;assert(r.w>60);return true;}
static void top_bar_control(SDL_FRect r,int action,bool available){button(r,action,"",-1,false,available);}
static void hud_panel(SDL_FRect r){assert(r.w>0);}
static struct {char text[256];float x,y;} drawn[256];static int drawn_count;
static float text_measure(int f,const char* s){(void)f;return strlen(s)*10*text_scale/100.f;}
static void text_draw(int f,const char* s,float x,float y,SDL_Color c){
    (void)f;(void)c;snprintf(drawn[drawn_count].text,256,"%s",s);drawn[drawn_count].x=x;drawn[drawn_count++].y=y;
}
''' + log_states + lines + '\n' + paragraph + bar_rect + storage + entries + panel + r'''
static void draw(void){button_count=drawn_count=0;draw_tactical_log();}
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
static bool overlap(SDL_FRect a,SDL_FRect b)
{return a.w>0&&b.w>0&&a.x<b.x+b.w&&b.x<a.x+a.w&&a.y<b.y+b.h&&b.y<a.y+a.h;}
static const char* last(void){return tactical_lines[(tactical_line_head+TACTICAL_LOG_CAPACITY-1)%TACTICAL_LOG_CAPACITY];}
static void fresh(void){
    modern_combat_log_reset();turn_based=realtime=false;
    tactical_log_state=LOG_OPEN;tactical_log_lines=0;saves=0;
}

static void contents(void){
    /* Same entries in both modes, none outside combat. */
    for(int mode=0;mode<3;mode++) {
        fresh();turn_based=mode==1;realtime=mode==2;
        modern_combat_log(1,"Dodge!");modern_combat_event(1,2,"You succeed.");modern_combat_damage(2,15,7,0);
        assert(tactical_line_count==(mode?3:0));
        if(!mode)continue;
        assert(!strcmp(tactical_lines[0],"Hero : Dodge!") && !strcmp(tactical_lines[1],"Hero -> Wolf : You succeed."));
        assert(!strcmp(last(),"Wolf : Damage: 15 Health, 7 Fatigue"));
        modern_combat_damage(2,0,0,0);assert(!strcmp(last(),"Wolf : Damage: 0 Health"));
        modern_combat_damage(2,0,4,0);assert(!strcmp(last(),"Wolf : Damage: 4 Fatigue"));
        modern_combat_damage(2,3,0,9);assert(!strcmp(last(),"Wolf : Damage: 3 Health, 9 Poison"));
        enabled=false;modern_combat_damage(2,3,0,0);assert(tactical_line_count==6);enabled=true;
    }
    /* A new game or a loaded save starts empty. */
    modern_combat_log_reset();realtime=false;draw();
    assert(!tactical_line_count && tactical_log_view()==LOG_NONE && !button_count && !drawn_count);
}

static void states(void){
    fresh();canvas_w=1600;scale_text(100);
    realtime=true;draw();
    /* The panel is open from the first moment, before anything is logged. */
    assert(tactical_log_view()==LOG_OPEN && button_count==3 && tactical_log_rect().h>0);
    SDL_FRect empty=tactical_log_rect();
    for(int i=0;i<40;i++)modern_combat_event(1,2,"You fail. | To Hit: 12% (57 > 12)");
    draw();SDL_FRect compact=tactical_log_rect();
    assert(drawn_count==5 && empty.y==compact.y && empty.h==compact.h);
    /* A few lines per click between two limits, whose buttons turn off. */
    assert(!available(1114) && available(1113) && available(1107) && !available(1108));
    tactical_log_resize(TACTICAL_LOG_STEP);draw();
    assert(saves==1 && tactical_log_lines==3 && drawn_count==8 && available(1114) && available(1113));
    for(int i=0;i<20;i++)tactical_log_resize(TACTICAL_LOG_STEP);
    draw();SDL_FRect tall=tactical_log_rect();
    assert(tall.h>3*compact.h && tall.y>=240 && tall.x==compact.x && fabsf(tall.y+tall.h-compact.y-compact.h)<.01f);
    assert(available(1114) && !available(1113));
    /* Closing keeps the height, which survives a smaller screen or larger text. */
    int lines=tactical_log_lines;saves=0;
    tactical_log_toggle();assert(saves==1 && tactical_log_state==LOG_MINIMIZED);
    /* Closed, its title strip is the only button, in the same corner. */
    draw();SDL_FRect strip=find(1106);
    assert(button_count==1 && !drawn_count && strip.x==tall.x && strip.w==tall.w);
    assert(strip.y+strip.h==tall.y+tall.h && strip.h==36 && strip.y+strip.h==890);
    tactical_log_toggle();assert(tactical_log_state==LOG_OPEN && tactical_log_rect().h==tall.h);
    scale_text(150);assert(tactical_log_rect().y>=240 && tactical_log_lines==lines);scale_text(100);
    tactical_log_lines=LOG_LINES_MAX;assert(tactical_log_rect().h==tall.h);
    tactical_log_resize(-TACTICAL_LOG_STEP);assert(tactical_log_lines==lines-3);
    for(int i=0;i<20;i++)tactical_log_resize(-TACTICAL_LOG_STEP);
    assert(!tactical_log_lines && tactical_log_rect().h==compact.h);
    /* Turn-based combat has the same button in the same place. */
    realtime=false;turn_based=true;tactical_log_state=LOG_MINIMIZED;draw();
    assert(button_count==1 && find(1106).x==strip.x && find(1106).y==strip.y);
    tactical_log_state=LOG_OPEN;draw();assert(find(1106).w<40 && find(1113).w>0);
    /* After the fight it folds, and reopening does not change the preference. */
    turn_based=false;now+=5000;assert(tactical_log_view()==LOG_OPEN);
    now+=5000;assert(tactical_log_view()==LOG_MINIMIZED);
    saves=0;tactical_log_toggle();assert(tactical_log_view()==LOG_OPEN && !saves);
    tactical_log_toggle();assert(tactical_log_view()==LOG_MINIMIZED && !saves && tactical_log_state==LOG_OPEN);
    /* Dialogs, panels, the journal and a hidden HUD own the screen. */
    turn_based=true;
    bool* const hiders[]={&hud_hidden,&journal,&panel_open};
    for(int i=0;i<3;i++) {
        *hiders[i]=true;draw();tactical_log_toggle();
        assert(!button_count && !tactical_log_region(compact.x+5,compact.y+5) && tactical_log_state==LOG_OPEN);
        *hiders[i]=false;
    }
    game_mode=INTGAME_MODE_DIALOG;draw();assert(!button_count);game_mode=INTGAME_MODE_MAIN;
}

static void input(void){
    fresh();turn_based=true;tactical_log_lines=LOG_LINES_MAX;canvas_w=1600;scale_text(100);
    char text[600];
    for(int i=0;i<30;i++){snprintf(text,sizeof(text),"entry %d with enough words that it needs to wrap over several rows here",i);modern_combat_log(1,text);}
    draw();SDL_FRect r=tactical_log_rect();
    /* Every row lies inside the panel, one line apart, below the header and left of the scroll buttons. */
    for(int i=0;i<drawn_count;i++) {
        assert(drawn[i].x==r.x+12 && drawn[i].x+text_measure(1,drawn[i].text)<=find(1107).x);
        assert(drawn[i].y>=r.y+36 && drawn[i].y+27<=r.y+r.h-9);
        for(int j=0;j<i;j++)assert(fabsf(drawn[i].y-drawn[j].y)>26.9f);
    }
    assert(drawn_count==(int)((r.h-36-9)/27));
    mouse_x=r.x+20;mouse_y=r.y+80;
    SDL_Event wheel={SDL_EVENT_MOUSE_WHEEL,{1}},click={SDL_EVENT_MOUSE_BUTTON_DOWN,{0}};
    assert(tactical_log_region(mouse_x,mouse_y) && tactical_log_event(&wheel) && tactical_log_scroll==2);
    assert(!tactical_log_event(&click));
    /* New entries leave the rows being read where they are. */
    draw();char before[256];strcpy(before,drawn[0].text);float y=drawn[0].y;
    modern_combat_log(1,"a new entry that is long enough to need more than one row");draw();
    assert(!strcmp(before,drawn[0].text) && drawn[0].y==y && tactical_log_scroll>3);
    tactical_log_move(100000);draw();
    bool first=false;for(int i=0;i<drawn_count;i++)if(strstr(drawn[i].text,"entry 0 "))first=true;
    assert(first);
    assert(!available(1107) && available(1108));
    wheel.wheel.y=-1;tactical_log_move(-100000);assert(tactical_log_event(&wheel) && !tactical_log_scroll);
    /* The world keeps its wheel and clicks elsewhere, and above the strip once closed. */
    mouse_x=r.x-5;assert(!tactical_log_event(&wheel) && !tactical_log_region(mouse_x,mouse_y));
    mouse_x=r.x+20;tactical_log_toggle();assert(!tactical_log_event(&wheel) && !tactical_log_region(mouse_x,mouse_y));
}

static void corner(void){
    /* Outside combat the strip remains while there is something to read. */
    const int screens[][2]={{800,600},{1280,1024},{1280,800},{1280,720},{3440,1440}};
    for(int s=0;s<5;s++)for(int scale=75;scale<=150;scale+=25) {
        fresh();now+=20000;canvas_w=screens[s][0]*900.f/screens[s][1];scale_text(scale);
        draw();assert(!button_count);
        turn_based=true;modern_combat_log(1,"Dodge!");turn_based=false;now+=20000;draw();
        SDL_FRect strip=find(1106),bar=bottom_bar_rect(0,0,BOTTOM_BAR_SOURCE_WIDTH,BOTTOM_BAR_SOURCE_HEIGHT);
        assert(button_count==1 && strip.w>=240 && !overlap(strip,bar) && strip.x+strip.w==canvas_w-8);
        assert(strip.x>=bar.x+bar.w?strip.y+strip.h==bar.y+bar.h:strip.y+strip.h==bar.y-10);
        tactical_log_toggle();draw();assert(find(1106).w<strip.w/3 && tactical_log_rect().y<strip.y);
    }
}

static void placement(void){
    const int screens[][2]={{800,600},{1024,768},{1280,1024},{1280,720},{1280,800},{1920,1080},{3440,1440}};
    for(unsigned s=0;s<sizeof(screens)/sizeof(screens[0]);s++)for(int scale=75;scale<=150;scale+=25)
        for(int size=0;size<2;size++)for(int mode=0;mode<2;mode++) {
            fresh();canvas_w=screens[s][0]*900.f/screens[s][1];scale_text(scale);
            turn_based=mode;realtime=!mode;tactical_log_lines=size?LOG_LINES_MAX:0;
            for(int i=0;i<40;i++)modern_combat_event(1,2,"You fail. | To Hit: 12% (57 > 12)");
            draw();
            SDL_FRect log=tactical_log_rect(),bar=bottom_bar_rect(0,0,BOTTOM_BAR_SOURCE_WIDTH,BOTTOM_BAR_SOURCE_HEIGHT);
            assert(log.x>=0 && log.x+log.w<=canvas_w && log.y>=0 && log.y+log.h<=900 && log.w>=240);
            assert(drawn_count>=(size?7:4) && available(1107));
            SDL_FRect portraits={12,88,94,bar.y-152},initiative={(canvas_w-930)/2,10,930,66},maintained={(canvas_w-482)/2,82,482,64};
            SDL_FRect quest={canvas_w-335,85,320,116},fighters={canvas_w/2-150,300,300,300};
            assert(!overlap(log,bar) && !overlap(log,portraits) && !overlap(log,initiative) && !overlap(log,maintained));
            assert(!overlap(log,quest) && !overlap(log,fighters));
            /* Messages above the bar end beside the log. */
            float width=tactical_log_clear_width(fminf(940,canvas_w-80)),bottom=bar.y-28;
            SDL_FRect message={(canvas_w-width)/2,bottom-120,width,120};
            assert(width>300);
            if(log.y+log.h<=bar.y)assert(!overlap(message,log));
            /* Hints of the bar and its controls move aside; those of the log stay on it. */
            SDL_FRect tip={canvas_w/2-300,bar.y-60,600,54};tip.x=tactical_log_hint_x(tip,canvas_w/2,bar.y);
            assert(tip.x>=8 && !overlap(tip,log));
            tip.x=log.x+20;tip.y=log.y+40;assert(tactical_log_hint_x(tip,log.x+30,log.y+20)==tip.x);
        }
}

/* The log shrinks under the pointer: repeated clicks must not reach the world. */
static void repeated(void){
    for(int mode=0;mode<3;mode++)for(int scale=75;scale<=150;scale+=25) {
        fresh();now+=20000;canvas_w=1600;scale_text(scale);turn_based=mode==1;realtime=mode==2;
        turn_based=mode<2;modern_combat_log(1,"Dodge!");
        if(!mode){turn_based=false;tactical_log_reading=true;now+=20000;}
        const int actions[]={1114,1106};
        for(int a=0;a<2;a++) {
            tactical_log_state=LOG_OPEN;tactical_log_lines=LOG_LINES_MAX;draw();
            SDL_FRect b=find(actions[a]),before=tactical_log_rect();float x=b.x+b.w/2,y=b.y+b.h/2;
            assert(before.w>0 && tactical_log_region(x,y));
            if(a)tactical_log_toggle();else tactical_log_resize(-TACTICAL_LOG_STEP);
            draw();assert(tactical_log_rect().y>y && !inside(find(1114),x,y) && !inside(find(1106),x,y));
            /* However long it takes, and with the shake of a hand. */
            for(int i=0;i<50;i++){now+=100;assert(tactical_log_region(x+i%5-2,y-i%4));}
            /* The rest of the old panel is free, and so is this spot once left. */
            assert(!tactical_log_region(before.x+20,y+3));
            assert(!tactical_log_region(x,y) && !tactical_log_region(x+1,y));
            if(a)tactical_log_toggle();
        }
        /* A few pixels are enough to leave. */
        const int away[][2]={{12,0},{-12,0},{0,12},{0,-12}};
        for(int i=0;i<4;i++) {
            tactical_log_lines=LOG_LINES_MAX;draw();SDL_FRect b=find(1114);float x=b.x+b.w/2,y=b.y+b.h/2;
            assert(tactical_log_region(x,y));tactical_log_lines=0;
            assert(tactical_log_region(x,y) && !tactical_log_region(x+away[i][0],y+away[i][1]) && !tactical_log_region(x,y));
        }
        /* Leaving a log that did not move keeps nothing, not even at its edge. */
        SDL_FRect r=tactical_log_rect();
        assert(tactical_log_region(r.x+30,r.y+1) && !tactical_log_region(r.x+30,r.y-1));
        assert(tactical_log_region(r.x+1,r.y+30) && !tactical_log_region(r.x-1,r.y+30));
        /* A dialog or panel that replaces the log gets its clicks at once. */
        assert(tactical_log_region(r.x+30,r.y+5));panel_open=true;assert(!tactical_log_region(r.x+30,r.y+5));panel_open=false;
    }
}

int main(void){
    scale_text(100);canvas_w=1600;
    contents();states();input();corner();placement();repeated();
    puts("PASS: combat log sizes, folding, placement, wrapping, scrolling, input, entries and reset");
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
for action, call in ((1106, 'tactical_log_toggle();'), (1113, 'tactical_log_resize(TACTICAL_LOG_STEP);'),
                     (1114, 'tactical_log_resize(-TACTICAL_LOG_STEP);')):
    assert f'if(action=={action}){{{call}return true;}}' in combat
assert 'case 1106:return KB_LOG;' in (ui / 'modern_keys.inc').read_text()
hover = cut(bar, 'static bool draw_bottom_hover(SDL_FRect content)\n{', '\n}')
assert 'tactical_log_rect()' in hover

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
