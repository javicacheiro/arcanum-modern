"""Long names, long lines and wrong placeholders in texts must not break the game."""
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile

source = Path(__file__).resolve().parents[1] / 'source/src'


def read(name):
    return (source / name).read_text(encoding='utf-8')


def function(text, name):
    start = re.search(r'^[\w *]*\b' + name + r'\([^;{]*\)\n\{', text, re.M).start()
    return text[start:text.index('\n}', start) + 2] + '\n'


def between(text, start, end):
    first = text.index(start)
    return text[first:text.index(end, first)]


dialog, objects, mes = read('game/dialog.c'), read('game/object.c'), read('game/mes.c')
journal, gamelib = read('ui/logbook_ui.c'), read('game/gamelib.c')

# Nothing may use a text from a file as a printf format, or copy a name without a size.
fixed = {'game/mes.c': 2, 'ui/intgame.c': 1}
for path in sorted([*source.glob('game/*.*'), *source.glob('ui/*.*')]):
    if path.suffix not in ('.c', '.inc'):
        continue
    text = path.read_text(encoding='utf-8')
    name = path.relative_to(source).as_posix()
    loose = re.findall(r'\bsnprintf\((?:[^,()]|\((?:[^()]|\([^()]*\))*\))+,(?:[^,()]|\((?:[^()]|\([^()]*\))*\))+,'
                       r'\s*(?!"|[A-Z_]+ "|\s)[^,]+', text)
    assert len(loose) == fixed.get(name, 0), (name, loose)
    assert not re.search(r'\bobject_examine\(', text), name

code = r'''
#include <assert.h>
#include <ctype.h>
#include <stdarg.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#define SDL_arraysize(a) (sizeof(a)/sizeof((a)[0]))
#define SDL_min(a,b) ((a)<(b)?(a):(b))
#define SDL_strcasecmp strcasecmp
#define SDL_strncasecmp strncasecmp
#define SDL_isdigit(c) isdigit((unsigned char)(c))
static size_t SDL_strlcpy(char* d,const char* s,size_t n){size_t l=strlen(s);if(n){size_t c=l<n-1?l:n-1;memcpy(d,s,c);d[c]=0;}return l;}
#define OBJ_HANDLE_NULL 0
#define FREE free
#define MAX_STRING 2000
#define MES_FILE_HANDLE_INVALID -1
#define tig_debug_printf(...) ((void)0)
#define tig_debug_println(...) ((void)0)
enum { OBJ_F_TYPE, OBJ_F_KEY_KEY_ID, OBJ_F_ITEM_DESCRIPTION_UNKNOWN, OBJ_F_PC_PLAYER_NAME, OBJ_F_DESCRIPTION,
       OBJ_F_PC_BLESSING_IDX, OBJ_F_PC_BLESSING_TS_IDX, OBJ_F_PC_CURSE_IDX, OBJ_F_PC_CURSE_TS_IDX,
       OBJ_F_PC_REPUTATION_IDX, OBJ_F_PC_REPUTATION_TS_IDX };
enum { OBJ_TYPE_PC=15, OBJ_TYPE_NPC, OBJ_TYPE_KEY, OBJ_TYPE_WEAPON };
enum { BASIC_SKILL_COUNT=12 };
#define IS_TECH_SKILL(sk) ((sk) >= BASIC_SKILL_COUNT)
#define GET_BASIC_SKILL(sk) (sk)
#define GET_TECH_SKILL(sk) ((sk) - BASIC_SKILL_COUNT)
typedef struct { int num; char* str; } MesFileEntry;
typedef int mes_file_handle_t;
typedef union { struct { unsigned days,milliseconds; }; uint64_t value; } DateTime;

static int type_of=OBJ_TYPE_PC;
static char long_name[3000];
static bool object_editor;
static int obj_field_int32_get(int64_t obj,int field){(void)obj;return field==OBJ_F_TYPE?type_of:0;}
static void obj_field_string_get(int64_t obj,int field,char** out){(void)obj;(void)field;*out=strdup(long_name);}
static bool obj_type_is_item(int type){return type==OBJ_TYPE_WEAPON;}
static bool item_is_identified(int64_t obj){(void)obj;return false;}
static const char* description_get(int n){(void)n;return long_name;}
static const char* key_description_get(int n){(void)n;return long_name;}
static int critter_description_get(int64_t a,int64_t b){(void)a;(void)b;return 0;}
''' + function(objects, 'object_examine_copy') + function(objects, 'object_examine_impl') \
    + (function(objects, 'object_examine') if re.search(r'^void object_examine\(', objects, re.M) else '') \
    + function(objects, 'object_examine_bounded') + r'''
enum { DIALOG_CLASSIC_TEXT_CAPACITY=1000 };
enum { PLAYER_NAME_LIMIT=22, PLAYER_NAME_TEXT_CAPACITY=768 };
static size_t dialog_utf8_prefix_length(const char* text,size_t length,size_t limit)
{ if(length<=limit)return length; while(limit&&((unsigned char)text[limit]&0xC0)==0x80)--limit; return limit; }
typedef struct { int64_t pc_obj,npc_obj; int before; char reply[1000]; int num_options; char options[5][1000]; int after;
    int field_17F0[5],field_1804[5]; char* actions[5]; } DialogState;
static const char* dialog_player_name(DialogState* s,char* b,size_t n){(void)s;(void)b;(void)n;return NULL;}
''' + between(dialog, 'typedef struct DialogProseView {', '/* A readable name can take') \
    + function(dialog, 'dialog_expand_player_name') + function(dialog, 'sub_416B00') + r'''
#define REPLY_W(s) ((s)->reply)
#define OPTION_W(s,i) ((s)->options[i])
''' + (function(dialog, 'dialog_option_params_set') if 'dialog_option_params_set' in dialog else r'''
static void dialog_option_params_set(char* option,const char* params){strcpy(&option[strlen(option)+1],params);}
''') + function(dialog, 'dialog_parse_params') + r'''
static void dialog_copy_npc_class_specific_msg(char* b,DialogState* s,int n){(void)s;(void)n;strcpy(b,"What training?");}
static void dialog_copy_pc_generic_msg(char* b,DialogState* s,int a,int z){(void)s;(void)a;(void)z;strcpy(b,"Forget it.");}
static void sub_417590(int v,int* a,int* b){*a=0;*b=v;}
static const char* basic_skill_name(int n){(void)n;return long_name;}
static const char* tech_skill_name(int n){(void)n;return long_name;}
''' + function(dialog, 'dialog_offer_training') + r'''
/* Reads the "G:" numbers with the real loop and returns what it stored. */
static unsigned int greeting_flags[10];
static int greeting_values[10];
static void greeting(const char* str)
{
    struct { unsigned int flags[10]; int guard[300]; } a;
    struct { int values[10]; int guard[300]; } b;
    memset(&a,0,sizeof(a));memset(&b,0,sizeof(b));
#define flags a.flags
#define values b.values
''' + between(function(dialog, 'sub_419260'), '    if (str != NULL) {', '    if ((flags[0] & 0x2)') + r'''
#undef flags
#undef values
    for(int i=0;i<300;i++)assert(!a.guard[i]&&!b.guard[i]);
    memcpy(greeting_flags,a.flags,sizeof(a.flags));memcpy(greeting_values,b.values,sizeof(b.values));
}
''' + (function(mes, 'mes_format') if 'mes_format' in mes else r'''
static void mes_format(char* d,size_t n,const char* f,const char* types,...)
{ va_list args; va_start(args,types); vsnprintf(d,n,f,args); va_end(args); }
''') + r'''
static int entries;
static int obj_arrayfield_length_get(int64_t obj,int field){(void)obj;(void)field;return entries;}
static unsigned obj_arrayfield_uint32_get(int64_t obj,int field,int index){(void)obj;(void)field;return 1000+index;}
static int64_t obj_arrayfield_int64_get(int64_t obj,int field,int index){(void)obj;return field==OBJ_F_PC_BLESSING_TS_IDX?2*index+1:2*index+2;}
typedef struct { int id; DateTime datetime; } BlessLogbookEntry;
typedef BlessLogbookEntry CurseLogbookEntry;
typedef struct { int reputation; DateTime datetime; } ReputationLogbookEntry;
''' + function(read('game/bless.c'), 'bless_get_logbook_data') + function(read('game/curse.c'), 'curse_get_logbook_data') \
    + function(read('game/reputation.c'), 'reputation_get_logbook_data') + r'''
static int datetime_compare(const DateTime* a,const DateTime* b){return a->value<b->value;}
enum { LOGBOOK_UI_TAB_BLESSINGS_AND_CURSES, LOGBOOK_UI_TAB_REPUTATIONS };
#define LIMIT 3000
''' + ''.join(re.findall(r'^#define MAX_(?:LOGBOOK|PAGE)\w+ .*\n', journal, re.M)) + r'''
static int logbook_ui_tab,logbook_ui_entry_count,logbook_ui_entry_ids[LIMIT],logbook_ui_entry_fonts[LIMIT];
static DateTime logbook_ui_entry_datetimes[LIMIT];
static int logbook_ui_font_active=1,logbook_ui_font_curse=2,logbook_ui_font_default=3;
static int64_t logbook_ui_obj=1;
static void load_journal(void)
{
    int index;
''' + between(journal, '    if (logbook_ui_tab == LOGBOOK_UI_TAB_REPUTATIONS) {', '    if (logbook_ui_tab == LOGBOOK_UI_TAB_KILLS') + r'''
}
''' + re.search(r'static int logbook_ui_page_spread_starts\[\w+\];', journal)[0] + r'''
static int logbook_ui_current_page=1,logbook_ui_last_visible_entry,sounds;
static void logbook_ui_refresh(void){logbook_ui_last_visible_entry++;}
#define gsound_play_sfx(a,b) ((void)sounds++)
''' + function(journal, 'logbook_ui_turn_page_right') + r'''
static const char* language;
static bool mes_load(const char* path,int* file){(void)path;*file=1;return true;}
static bool mes_search(int file,MesFileEntry* e){(void)file;(void)e;return true;}
static void mes_get_msg(int file,MesFileEntry* e){(void)file;e->str=(char*)language;}
static void mes_unload(int file){(void)file;}
''' + re.search(r'#define GAMELIB_LOCALE_LENGTH .*\n', gamelib)[0] \
    + function(gamelib, 'gamelib_get_locale') + r'''
static void name_of(int length){memset(long_name,'n',length);long_name[length]=0;}
static void expect(const char* format,const char* types,const char* wanted,int number)
{
    char out[64];
    if(!strcmp(types,"d"))mes_format(out,sizeof(out),format,types,number);
    else if(!strcmp(types,"s"))mes_format(out,sizeof(out),format,types,"Heal");
    else mes_format(out,sizeof(out),format,types,number,number+1);
    if(strcmp(out,wanted)){fprintf(stderr,"[%s] gave [%s], wanted [%s]\n",format,out,wanted);abort();}
}

int main(int argc,char** argv)
{
    const char* mode=argc>1?argv[1]:"";
    static DialogState state={.pc_obj=1,.npc_obj=2,.before=77,.after=77};
    if(!strcmp(mode,"line")){
        char* exact=malloc(1000);
        char wit[]="Write to MasterOfWit@troikagames.com";
        char two[]="Hello @pcname@, mail me@home.",old[]="Hello @pcname@, I am @NPCNAME@. @other@!";
        name_of(5);
        sub_416B00(exact,wit,&state);assert(!strcmp(exact,wit));
        sub_416B00(exact,two,&state);assert(!strcmp(exact,"Hello nnnnn, mail me@home."));
        sub_416B00(exact,old,&state);assert(!strcmp(exact,"Hello nnnnn, I am nnnnn. !"));
        char text[2000];memset(text,'a',1999);text[1999]=0;
        sub_416B00(exact,text,&state);assert(strlen(exact)==999&&!strncmp(exact,text,999));
        name_of(2500);
        sub_416B00(exact,two,&state);assert(strlen(exact)==999&&!strncmp(exact,"Hello nnn",9));
        char* small=malloc(40);
        for(type_of=OBJ_TYPE_PC;type_of<=OBJ_TYPE_WEAPON;type_of++){object_examine_bounded(1,2,small,40);assert(strlen(small)==39);}
        free(small);free(exact);
    }else if(!strcmp(mode,"options")){
        char* option=malloc(1000);
        char params[998];
        strcpy(option,"Where is it?");dialog_option_params_set(option,"$10, 5,6");
        assert(!strcmp(option,"Where is it?")&&!strcmp(option+13,"$10, 5,6"));
        memset(option,'o',999);option[999]=0;memset(params,'5',900);params[900]=0;
        dialog_option_params_set(option,params);
        assert(strlen(option)==98&&!strcmp(option+99,params));
        memset(params,'5',997);params[997]=0;
        dialog_option_params_set(option,params);assert(!strcmp(option+strlen(option)+1,params));
        free(option);
        int skills[100];char list[]="1,2,13,14,3,4,5";
        name_of(1500);
        int count=dialog_parse_params(skills,list);assert(count==7);
        dialog_offer_training(skills,count,9,&state);
        assert(state.before==77&&state.after==77&&state.num_options==5);
        for(int i=0;i<4;i++)assert(strlen(state.options[i])==999);
        assert(!strcmp(state.options[4],"Forget it.")&&state.field_1804[4]==9&&state.field_1804[3]==14);
        name_of(5);dialog_offer_training(skills,2,9,&state);
        assert(state.num_options==3&&!strcmp(state.options[1],"nnnnn")&&!strcmp(state.options[2],"Forget it."));
        greeting("1 0, 2 5, 9 0");
        assert(greeting_flags[1]==2&&greeting_flags[2]==4&&greeting_values[2]==5&&greeting_flags[9]==2&&!greeting_flags[3]);
        greeting("250 7, 10 1, 3 4, ");
        assert(greeting_flags[3]==4&&greeting_values[3]==4&&!greeting_flags[0]);
    }else if(!strcmp(mode,"format")){
        expect("It will cost %d coins (100%%).","d","It will cost 250 coins (100%).",250);
        expect("%5d|%-5d","d","  250|%-5d",250);
        expect("%05d%s","dd","00250251",250);
        expect("[%s Skill]","s","[Heal Skill]",0);
        expect("%10.2s|","s","        He|",0);
        expect("Level %s","d","Level 7",7);
        expect("Level %n%n","d","Level 7%n",7);
        expect("[%d Skill]","s","[Heal Skill]",0);
        expect("%s, %s, %s","s","Heal, %s, %s",0);
        expect("100%! %q %","d","100%! %q %",7);
        expect("%2$d of %1$d","dd","8 of 7",7);
        expect("%9$d %*d","dd","%9$d %*d",7);
        expect("no number","d","no number",7);
        char tiny[6];mes_format(tiny,sizeof(tiny),"ab%dcd","d",12345);assert(!strcmp(tiny,"ab123"));
        mes_format(tiny,sizeof(tiny),"abcdefgh","d",1);assert(!strcmp(tiny,"abcde"));
        mes_format(tiny,1,"%d","d",1);assert(!*tiny);
    }else if(!strcmp(mode,"journal")){
        for(logbook_ui_tab=0;logbook_ui_tab<2;logbook_ui_tab++){
            int counts[]={0,3,100,101,1400,5000};
            for(int i=0;i<6;i++){
                int columns=logbook_ui_tab?1:2;
                entries=counts[i];load_journal();
                int shown=SDL_min(entries,logbook_ui_tab?2000:LIMIT/2);
                assert(logbook_ui_entry_count==columns*shown);
                for(int j=0;j<logbook_ui_entry_count;j++)assert(logbook_ui_entry_ids[j]==1000+j/columns);
            }
        }
        logbook_ui_entry_count=LIMIT;
        for(int i=0;i<300;i++)logbook_ui_turn_page_right();
        assert(sounds==99&&logbook_ui_current_page==199);
        language="fr";assert(!strcmp(gamelib_get_locale(),"fr"));
        language="French (Canada)";assert(!strcmp(gamelib_get_locale(),"Fre"));
    }else return 2;
    printf("PASS: %s\n",mode);
}
'''
with tempfile.TemporaryDirectory(prefix='renaissance-safe-texts-') as temporary:
    path = Path(temporary) / 'test.c'
    binary = Path(temporary) / 'test'
    path.write_text(code, encoding='utf-8')
    subprocess.run([*shlex.split(os.environ.get('CC', 'cc')), '-std=gnu17', '-Wall', '-Wextra', '-Werror',
                    '-Wno-unused-function', '-Wno-unused-parameter', '-Wno-format-nonliteral',
                    '-Wno-format-truncation', '-UNDEBUG', str(path), '-o', str(binary)], check=True)
    modes = ('line', 'options', 'format', 'journal')
    results = {mode: subprocess.run([str(binary), mode]).returncode for mode in modes}
    assert not any(results.values()), results
