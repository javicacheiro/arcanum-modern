#!/usr/bin/env python3
"""Log panel: sizes, placement, wrapping, input, entries, filters, capacity, speed and session reset."""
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


strip = cut((ui / 'modern_combat_panel.inc').read_text(), 'static SDL_FRect combat_points_rect(void)', 'static SDL_FRect combat_end_turn_rect(void)')
log_states = cut(modern, 'enum { LOG_NONE', '\ntypedef struct NativeFont')
menu_paragraph = '{return menu_paragraph_aligned(text,rect,offset,color,false);}\n'
paragraph = 'static int text_paragraph(int font,float line_height,const char* text,SDL_FRect rect,int offset,SDL_Color color,' + cut(modern, 'bool align_center)\n{\n    int row=0', menu_paragraph) + menu_paragraph
lines = '\n'.join(line for line in modern.splitlines() if line.startswith('static float text_line_height('))
storage = '\n'.join(cut(combat, line, ';') + ';' for line in ('static bool tactical_log_reading', 'static Uint64 tactical_log_combat_time'))
entries = (ui / 'modern_log.inc').read_text() + cut(combat, '/* The history belongs to one game session. */', '/* The last order the engine refused')
panel = cut(combat, '/* The last blows stay readable', 'static void tactical_portraits_clear(')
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
enum {SDL_EVENT_MOUSE_WHEEL=1,SDL_EVENT_MOUSE_BUTTON_DOWN,INTGAME_MODE_MAIN=0,INTGAME_MODE_DIALOG=10,TC_LOG};
typedef struct {int type;struct {float y;} wheel;} SDL_Event;
static const SDL_Color GOLD={1,0,0,0},MUTED={3,0,0,0};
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
static void top_bar_control(SDL_FRect r,int action,bool available){button(r,action,"",-1,false,available);}
static void hud_panel(SDL_FRect r){assert(r.w>0);}
static struct {float x,y,w,h;} marks[256];static int mark_count,rules;static float rule_y;
static void fill(SDL_FRect r,SDL_Color c){(void)c;marks[mark_count].x=r.x;marks[mark_count].y=r.y;marks[mark_count].w=r.w;marks[mark_count++].h=r.h;}
static void rule(float x,float y,float w,SDL_Color c){(void)x;(void)w;(void)c;rules++;rule_y=y;}
static struct {char text[256];float x,y;SDL_Color c;} drawn[256];static int drawn_count;
static float text_measure(int f,const char* s){(void)f;return strlen(s)*10*text_scale/100.f;}
static void text_draw(int f,const char* s,float x,float y,SDL_Color c){
    (void)f;drawn[drawn_count].c=c;snprintf(drawn[drawn_count].text,256,"%s",s);drawn[drawn_count].x=x;drawn[drawn_count++].y=y;
}
''' + log_states + lines + '\n' + paragraph + bar_rect + 'static bool tactical_active(void){return turn_based;}\n' + strip + storage + entries + panel + r'''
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
static bool overlap(SDL_FRect a,SDL_FRect b)
{return a.w>0&&b.w>0&&a.x<b.x+b.w&&b.x<a.x+a.w&&a.y<b.y+b.h&&b.y<a.y+a.h;}
static const char* last(void){return log_entry(log_count-1)->text;}
static void fresh(void){
    modern_combat_log_reset();turn_based=realtime=false;
    tactical_log_state=LOG_OPEN;tactical_log_lines=0;tactical_log_filter=LOG_ALL;saves=0;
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
    assert(!log_count && tactical_log_view()==LOG_NONE && !button_count && !drawn_count);
}

static void states(void){
    fresh();canvas_w=1600;scale_text(100);
    realtime=true;draw();
    /* The panel is open from the first moment, before anything is logged. */
    assert(tactical_log_view()==LOG_OPEN && button_count==6 && tactical_log_rect().h>0);
    SDL_FRect empty=tactical_log_rect();
    for(int i=0;i<40;i++)modern_combat_event(1,2,"You fail. | To Hit: 12% (57 > 12)");
    draw();SDL_FRect compact=tactical_log_rect();
    assert(drawn_count==5 && empty.y==compact.y && empty.h==compact.h);
    /* A few lines per click between two limits, whose buttons turn off. */
    assert(!available(1119) && available(1118) && available(1107) && !available(1108));
    tactical_log_resize(TACTICAL_LOG_STEP);draw();
    assert(saves==1 && tactical_log_lines==3 && drawn_count==8 && available(1119) && available(1118));
    for(int i=0;i<20;i++)tactical_log_resize(TACTICAL_LOG_STEP);
    draw();SDL_FRect tall=tactical_log_rect();
    assert(tall.h>3*compact.h && tall.y>=240 && tall.x==compact.x && fabsf(tall.y+tall.h-compact.y-compact.h)<.01f);
    assert(available(1119) && !available(1118));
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
    tactical_log_state=LOG_OPEN;draw();assert(find(1106).w<40 && find(1118).w>0);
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
    /* Every row lies inside the panel, one line apart, below the filters and left of the scroll buttons. */
    for(int i=0;i<drawn_count;i++) {
        assert(drawn[i].x==r.x+23 && drawn[i].x+text_measure(1,drawn[i].text)<=find(1107).x);
        assert(drawn[i].y>=r.y+66 && drawn[i].y+27<=r.y+r.h-9);
        for(int j=0;j<i;j++)assert(fabsf(drawn[i].y-drawn[j].y)>26.9f);
    }
    assert(drawn_count==(int)((r.h-66-9)/27));
    mouse_x=r.x+20;mouse_y=r.y+100;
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

static bool shown(const char* s){for(int i=0;i<drawn_count;i++)if(strstr(drawn[i].text,s))return true;return false;}
static void conversation(void){
    fresh();now+=20000;canvas_w=1600;scale_text(100);
    /* Outside combat a conversation brings the closed strip and never opens the log. */
    modern_conversation_begin();modern_conversation_line(2,"Halt!",NULL,false);modern_conversation_line(1,"Why?","Pourquoi ?",true);
    draw();assert(log_count==2 && tactical_log_view()==LOG_MINIMIZED && button_count==1 && !drawn_count && !saves);
    now+=1000000;assert(tactical_log_view()==LOG_MINIMIZED);
    assert(!strcmp(log_entry(0)->text,"Wolf : Halt!") && !strcmp(last(),"Hero : Pourquoi ?"));
    assert(log_entry(0)->start && !log_entry(1)->start);
    /* Nothing covers the dialogue, even when the log was open before it. */
    tactical_log_toggle();game_mode=INTGAME_MODE_DIALOG;draw();assert(!button_count && !tactical_log_rect().w);
    game_mode=INTGAME_MODE_MAIN;assert(tactical_log_view()==LOG_OPEN);
    modern_conversation_line(2,"  ",NULL,false);modern_conversation_line(0,"Nobody",NULL,false);assert(log_count==2);
    turn_based=true;modern_combat_event(1,2,"You succeed.");turn_based=false;
    modern_conversation_begin();modern_conversation_line(2,"Again?",NULL,false);
    tactical_log_combat_time=0;tactical_log_reading=true;draw();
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
    tactical_log_move(7);draw();char first[256];strcpy(first,drawn[0].text);float y=drawn[0].y;
    modern_conversation_line(1,"Another long answer that also needs some rows of the log",NULL,true);
    game_mode=INTGAME_MODE_DIALOG;modern_conversation_line(2,"Said while the log is hidden, and long enough to wrap",NULL,false);
    game_mode=INTGAME_MODE_MAIN;draw();assert(!strcmp(first,drawn[0].text) && y==drawn[0].y);
    tactical_log_move(-100000);modern_conversation_line(2,"Newest",NULL,false);draw();assert(shown("Newest"));
    modern_combat_log_reset();draw();assert(!log_count && !log_bytes && !log_shown_rows && !button_count);
}

static void filters(void){
    /* The filters fit side by side in the smallest panel, long translations and large text included. */
    const char* longest[]={"Alles anzeigen","Unterhaltungen","Kampfhandlungen"};
    const float canvases[]={1200,1492,1600}; /* Above the bar, the narrowest beside it, and 16:9. */
    for(int size=0;size<2;size++)for(int scale=75;scale<=150;scale+=25)for(int screen=0;screen<3;screen++) {
        fresh();turn_based=true;canvas_w=canvases[screen];scale_text(scale);
        if(size)for(int i=0;i<3;i++)labels[i]=longest[i];
        draw();SDL_FRect r=tactical_log_rect(),a=find(1115),b=find(1116),c=find(1117);
        assert(a.x>=r.x+9 && b.x>=a.x+a.w+4 && c.x>=b.x+b.w+4 && c.x+c.w<=r.x+r.w-9);
        assert(a.w>40 && b.w>a.w-1 && a.y>=find(1106).y+find(1106).h && a.h>=24);
        assert(render_scale==1.5f && c.x+c.w>=r.x+r.w-11);
        if(!size && scale<=100 && !screen)assert(smallest_label==1 && b.w>=text_measure(0,labels[1])+22);
    }
    labels[0]="All";labels[1]="Conversations";labels[2]="Combat";
}

static double seconds(clock_t from){return (double)(clock()-from)/CLOCKS_PER_SEC;}
static void capacity(void){
    fresh();now+=20000;canvas_w=1200;scale_text(100);
    char text[400];
    for(int i=0;i<LOG_CAPACITY+500;i++) {
        snprintf(text,sizeof(text),"%d says something of a usual length, with a second sentence after the first one. And a third.",i);
        modern_conversation_line(1+i%2,text,NULL,i%2);
    }
    assert(log_count==LOG_CAPACITY && !strncmp(log_entry(0)->text,"Hero : 500 ",11) && log_bytes<2*1024*1024);
    tactical_log_toggle();
    clock_t from=clock();draw();double first=seconds(from);
    int total=0;for(int i=0;i<log_count;i++)total+=log_entry(i)->rows;
    assert(total==log_shown_rows && log_shown_rows>2*LOG_CAPACITY);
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
            assert(!overlap(log,combat_points_rect()));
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
        const int actions[]={1119,1106};
        for(int a=0;a<2;a++) {
            tactical_log_state=LOG_OPEN;tactical_log_lines=LOG_LINES_MAX;draw();
            SDL_FRect b=find(actions[a]),before=tactical_log_rect();float x=b.x+b.w/2,y=b.y+b.h/2;
            assert(before.w>0 && tactical_log_region(x,y));
            if(a)tactical_log_toggle();else tactical_log_resize(-TACTICAL_LOG_STEP);
            draw();assert(tactical_log_rect().y>y && !inside(find(1119),x,y) && !inside(find(1106),x,y));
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
            tactical_log_lines=LOG_LINES_MAX;draw();SDL_FRect b=find(1119);float x=b.x+b.w/2,y=b.y+b.h/2;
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
    contents();states();input();conversation();filters();capacity();corner();placement();repeated();
    puts("PASS: log sizes, folding, placement, wrapping, scrolling, input, entries, filters, capacity and reset");
}
'''
with tempfile.TemporaryDirectory(prefix='arcanum-combat-log-') as folder:
    path = Path(folder)
    (path / 'test.c').write_text(code)
    subprocess.run([*shlex.split(os.environ.get('CC', 'cc')), '-std=c17', '-Wall', '-Wextra', '-Werror',
                    '-Wno-format-truncation', str(path / 'test.c'), '-lm', '-o', str(path / 'test')], check=True)
    subprocess.run([str(path / 'test')], check=True)

# Clicks over the log are HUD clicks, and the log sees the wheel before the zoom.
assert 'if(tactical_log_region(x,y))return true;' in cut(modern, 'static bool hud_fixed_region(float x,float y)\n{', '\n}')
events = cut(modern, 'static bool handle_ui_event(SDL_Event* event)\n{', '\n}')
assert events.index('tactical_log_event(event)') < events.index('world_zoom_event(event)')
for action, call in ((1106, 'tactical_log_toggle();'), (1118, 'tactical_log_resize(TACTICAL_LOG_STEP);'),
                     (1119, 'tactical_log_resize(-TACTICAL_LOG_STEP);')):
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
