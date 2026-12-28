#!/usr/bin/env python3
"""Check the inventory, map and journal toggles and the production settings file across launches."""
import os
from pathlib import Path
import shlex
import subprocess
import tempfile

from player_text_fixture import legacy_setting_source

src = Path(__file__).resolve().parents[1] / "source/src"
ui = (src / "ui/modern_ui.c").read_text()
panels = (src / "ui/modern_panels.inc").read_text()
notebook = (src / "ui/modern_notebook.inc").read_text()
journal_open = ui[ui.index("void modern_ui_journal_open(void)"):ui.index("void modern_ui_journal_close(void)")]
journal_actions = notebook[notebook.index("static void notebook_action("):notebook.index("    int index=(action-2000)")]
map_toggle = panels[panels.index("    if(action==2191)"):panels.index("    if(action>=2200")]
# Compile only the two functions under test, not unrelated APIs between them.
def settings_function(name):
    start = ui.index(f"static void {name}(void)\n{{")
    return ui[start:ui.index("\n}", start) + 2]


settings = "\n".join(settings_function(name) for name in ("save_settings", "load_settings"))
speed_enum = panels[panels.index("enum { MAP_SPEED_ACTION="):]
speed_enum = speed_enum[:speed_enum.index("\n")]
speed_action = panels[panels.index("    if(p==3 && action>=MAP_SPEED_ACTION"):]
speed_action = speed_action[:speed_action.index("\n") + 1]
travel_state = ui[ui.index("enum { TRAVEL_SPEED_DEFAULT="):]
travel_state = travel_state[:travel_state.index("static bool settings_loaded")]
toggle = panels[panels.index("    if(p==2 && action>=2400"):panels.index("    if(p==2 && (action==776")]

code = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <strings.h>
#include <string.h>
#define SDL_strcasecmp strcasecmp
#define SDL_getenv getenv
static bool SDL_RenamePath(const char* from, const char* to) { return rename(from, to) == 0; }
#include "game/text_encoding_selection.h"

typedef struct { int cap, rate; } ProgressionRules;
static ProgressionRules rules;
#define modern_progression_rules(defaults) rules
#define modern_progression_set_rules(value,defaults) (rules=(value))
static int text_scale, button_scale, game_encoding, inventory_compare_scroll, inventory_filter, stock_first;
static bool follow_camera, skip_map_generation, settings_loaded;
enum {ITEM_SORT_SIZE};static int inventory_sort_order;
static int modern_inventory_sort(void){return inventory_sort_order;}
static void modern_inventory_sort_set(int order){if(order>=0 && order<4)inventory_sort_order=order;}
static bool inventory_searching, inventory_compare=true, memos_visible=true;
static bool map_exits_visible;
static bool journal, dirty, journal_favorites, journal_favorites_default;
enum { LOG_NONE = -1, LOG_MINIMIZED, LOG_OPEN };
enum { LOG_LINES_MAX = 99 };
static int tactical_log_state,tactical_log_lines,tactical_log_filter;
enum { LOG_ALL, LOG_CONVERSATIONS, LOG_COMBAT };
static int spread, chapter, quest_filter, journal_jump=-1, tracked_quest=42;
static char search[64];
#define tig_mouse_set_button(button,down) ((void)0)
#define modern_intgame_action(action) modern_ui_journal_open()
static char configured_encoding[GAME_TEXT_ENCODING_NAME_CAPACITY];
static const char* encoding_source;
typedef enum { GAME_TEXT_CP1252, GAME_TEXT_CP1250, GAME_TEXT_CP1251, GAME_TEXT_UTF8 } GameTextEncoding;
#define parse_game_encoding(name) game_text_encoding_is_utf8(name)
#define inventory_search_focus(on) (inventory_searching=(on))
''' + legacy_setting_source(src / 'ui') + travel_state + settings + speed_enum + r'''
static bool speed_choice(int action) {
    int p=3;
''' + speed_action + r'''
    return false;
}
static bool inventory_action(int action) {
    int p=2;
''' + toggle + r'''
    return false;
}

static bool map_action(int action) {
''' + map_toggle + r'''
    return false;
}
''' + journal_open + journal_actions + r'''
}

int main(int argc, char** argv) {
    assert(argc==5);
    load_settings();
    modern_ui_journal_open();
    assert(inventory_compare==atoi(argv[1]));
    assert(memos_visible==atoi(argv[2]));
    assert(journal_favorites==atoi(argv[3]));
    const char* action=argv[4];
    assert(map_exits_visible == (strcmp(action,"exits_hidden")!=0));
    if (!strncmp(action,"exits",5)) {
        assert(map_action(752));
    } else if (!strcmp(action,"compare")) {
        assert(text_scale==125 && button_scale==150 && follow_camera && skip_map_generation);
        assert(rules.cap==100 && rules.rate==75 && game_encoding);
        stock_first=3;
        inventory_compare_scroll=4;
        assert(inventory_action(2406) && stock_first==3);
        assert(inventory_action(2402) && stock_first==0);
        assert(inventory_compare!=atoi(argv[1]) && inventory_compare_scroll==0);
    } else if (!strcmp(action,"notes")) {
        assert(map_action(2191));
        assert(memos_visible!=atoi(argv[2]));
    } else if (!strcmp(action,"favorites")) {
        spread=3;
        dirty=false;
        notebook_action(2300);
        assert(journal_favorites!=atoi(argv[3]) && dirty && spread==0);
    } else if (!strcmp(action,"tracked")) {
        notebook_action(2301);
        assert(!journal_favorites && journal_jump==42 && chapter==1);
        save_settings();
        modern_ui_journal_open();
        assert(journal_favorites);
    } else if (!strncmp(action,"speed",5)) {
        const char* expected=getenv("EXPECT_SPEED");
        assert(expected && travel_speed==atoi(expected));
        if (action[5]) {
            int index=action[5]-'0';
            assert(!speed_choice(MAP_SPEED_ACTION-1) && !speed_choice(MAP_SPEED_ACTION+4));
            assert(speed_choice(MAP_SPEED_ACTION+index) && travel_speed==1<<index);
        }
    } else if (!strcmp(action,"save")) {
        save_settings();
    } else {
        assert(!strcmp(action,"check"));
    }
    /* Open at its smallest height unless saved otherwise. */
    assert(tactical_log_state==atoi(getenv("EXPECT_LOG")?getenv("EXPECT_LOG"):"1"));
    assert(tactical_log_lines==atoi(getenv("EXPECT_LINES")?getenv("EXPECT_LINES"):"0"));
    assert(tactical_log_filter==atoi(getenv("EXPECT_FILTER")?getenv("EXPECT_FILTER"):"0"));
    const char* legacy=getenv("EXPECT_LEGACY");
    static const char* const names[]={"windows-1252","windows-1250","windows-1251"};
    if(legacy)assert(!strcmp(legacy_encoding_known?names[legacy_encoding]:"none",legacy));
    return 0;
}
'''

with tempfile.TemporaryDirectory() as work:
    folder = Path(work)
    ini = folder / "modern-ui/settings.ini"
    ini.parent.mkdir()
    exe = folder / "panels"
    subprocess.run([*shlex.split(os.environ.get("CC", "cc")), "-std=c17", "-Wall", "-Wextra",
                    "-Werror", "-I", str(src), "-x", "c", "-", "-o", str(exe)],
                   input=code, text=True, check=True)

    def launch(compare=True, notes=True, favorites=False, action="check", **extra):
        env = os.environ.copy()
        env.pop("ARCANUM_GAME_ENCODING", None)
        env.pop("ARCANUM_LEGACY_GAME_ENCODING", None)
        env.update(extra)
        flags = [str(int(value)) for value in (compare, notes, favorites)]
        subprocess.run([exe, *flags, action], cwd=folder, env=env, check=True)

    launch()
    # Route speed defaults to 4x, survives relaunches and rejects other values.
    speed = 4
    for index in range(4):
        launch(action=f"speed{index}", EXPECT_SPEED=str(speed))
        speed = 1 << index
        launch(action="speed", EXPECT_SPEED=str(speed))
    for invalid in ("0", "3", "5", "16", "8x", ""):
        ini.write_text(f"MapTravelSpeed={invalid}\n")
        launch(action="speed", EXPECT_SPEED="4")
    ini.unlink()
    ini.write_text("TextScale=125\nButtonTextScale=150\nFollowCamera=1\nSkipMapGeneration=1\n"
                   "LevelCap=100\nXPGain=75\nGameEncoding=utf-8\n")
    launch(action="compare")
    launch(False, True, False, "notes")
    launch(False, False, False, "favorites")
    launch(False, False, True, "tracked")
    launch(False, False, True, "compare")
    launch(True, False, True, "notes")
    launch(True, True, True, "favorites")
    launch(action="exits")
    launch(action="exits_hidden")
    launch()
    for invalid in ("2", "0invalid", "1invalid", ""):
        ini.write_text(f"CompareEquipment={invalid}\nShowMapNotes={invalid}\nShowMapExits={invalid}\nJournalFavoritesOnly={invalid}\n")
        launch()

    # The chosen inventory order is kept. Unknown orders fall back to size.
    for stored, kept in (("2", 2), ("7", 0), ("1x", 0), ("", 0)):
        ini.write_text(f"InventorySort={stored}\n")
        launch(action="save")
        assert f"InventorySort={kept}\n" in ini.read_text()
    # Open or closed is kept apart from the height. The tall log of older files opens tall.
    for text, log, lines in (("CombatLog=0\n", "0", "0"), ("CombatLog=1\n", "1", "0"), ("CombatLog=2\n", "1", "99"),
                             ("CombatLog=0\nCombatLogLines=6\n", "0", "6"), ("CombatLogLines=12\n", "1", "12")):
        ini.write_text(text)
        launch(action="save", EXPECT_LOG=log, EXPECT_LINES=lines)
        assert f"CombatLog={log}\nCombatLogLines={lines}\n" in ini.read_text()
        launch(EXPECT_LOG=log, EXPECT_LINES=lines)
    for choice in "012":
        ini.write_text(f"LogFilter={choice}\n")
        launch(action="save", EXPECT_FILTER=choice)
        assert f"LogFilter={choice}\n" in ini.read_text()
    for invalid in ("LogFilter=3", "LogFilter=-1", "LogFilter=1x", "CombatLog=3", "CombatLog=-1", "CombatLog=2x", "CombatLog=", "CombatLogLines=-1", "CombatLogLines=100", "CombatLogLines=5x"):
        ini.write_text(invalid + "\n")
        launch()
    ini.unlink()

    # The code page of older saves survives every rewrite of the file. The
    # variable wins for one launch and is never stored.
    base = "TextScale=125\nGameEncoding=utf-8\n"
    for line, override, used in (
            ("windows-1252", None, "windows-1252"), ("CP1250", None, "windows-1250"),
            ("Windows-1251", None, "windows-1251"), ("windows-1252", "windows-1251", "windows-1251"),
            ("windows-1252", "utf-8", "none"), ("windows-1252", "", "windows-1252"),
            ("utf-8", None, "none"), ("latin1", None, "none"), (None, None, "none"),
            (None, "cp1251", "windows-1251")):
        ini.write_text(base + (f"LegacyGameEncoding={line}\n" if line else ""))
        extra = {} if override is None else {"ARCANUM_LEGACY_GAME_ENCODING": override}
        launch(action="save", EXPECT_LEGACY=used, **extra)
        saved = ini.read_text().splitlines()
        assert [x for x in saved if "Legacy" in x] == ([f"LegacyGameEncoding={line}"] if line else []), saved
        assert "GameEncoding=utf-8" in saved and "TextScale=125" in saved, saved
    ini.write_text("LegacyGameEncoding=windows-1251\nLegacyGameEncoding=windows-1252\n")
    launch(action="save", EXPECT_LEGACY="windows-1252")
    assert not [x for x in ini.read_text().splitlines() if x.startswith("GameEncoding")]
