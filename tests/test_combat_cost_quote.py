#!/usr/bin/env python3
"""During turns the bar keeps the points, and using or picking up shows its cost."""
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile

ui = Path(__file__).resolve().parents[1] / "source/src/ui"
intgame = (ui / "intgame.c").read_text(encoding="utf-8")
combat = (ui / "modern_combat.inc").read_text(encoding="utf-8")
bar = (ui / "modern_bottom_bar.inc").read_text(encoding="utf-8")

start = intgame.index("bool modern_combat_preview_at(")
begin = intgame.index("        p->reachable = p->in_range && !p->blocked;\n    } else", intgame.index("p->kind = 1;", start))
begin = intgame.index("    } else", begin)
quote = "    if (false) {\n" + intgame[begin:intgame.index("    int steps = p->count", begin)]

hover = bar[bar.index("static bool draw_bottom_hover("):]
above = re.search(r"    if\((needed>content\.h.*)\) \{\n", hover)[1]
shown = re.search(r"        bool preview=(tactical_has_preview .*);\n", combat)[1]
start = combat.index("static void draw_tactical_preview(void)")
pad = (ui / "modern_gamepad_ui.inc").read_text(encoding="utf-8")
start_pad = pad.index("static bool pad_combat_preview(ModernCombatPreview* preview)")
pad_preview = pad[start_pad:pad.index("\n}", start_pad) + 2] + "\n"
start_refusal = combat.index("static const char* tactical_refusal(")
refusal = combat[start_refusal:combat.index("\n}", start_refusal) + 2] + "\n"
cost = re.search(r"        int cost=(.*?),after=pa-cost;\n", combat)[1]
label = re.search(r"    const char\* action=(.*?);\n", combat[start:], re.S)[1]

code = r"""
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define OBJ_HANDLE_NULL 0
enum { GROUND, DOOR, ITEM, WALL, LOG };
enum { TC_MOVE, TC_ATTACK, TC_RANGE, TC_BLOCKED, ITEM_INV_LOC_WEAPON };
enum { INTGAME_MODE_MAIN, INTGAME_MODE_SPELL };
typedef struct { int max; unsigned char rotations[200]; } AnimPath;
typedef struct { int64_t actor, target, location, path[201]; int kind, cost, count, step_cost; bool reachable, resources, affordable, in_range, blocked, skill_blocked; } ModernCombatPreview;
static bool alt, open = true, turns, tactical_has_preview = true, panel, over_hud;
static ModernCombatPreview tactical_preview;
enum { SDL_KMOD_ALT = 1 };
static bool tig_kb_get_modifier(int m) { assert(m == SDL_KMOD_ALT); return alt; }
static bool modern_alt_key(bool companion) { assert(!companion); return alt; }
static bool obj_type_is_item(int type) { return type == ITEM; }
static bool anim_has_interaction_path(int64_t o) { return o == DOOR; }
/* The hero stands at 100. A walk ends on the tile, a use one tile before. */
static bool steps(AnimPath* path, int64_t n) { memset(path, 0, sizeof(*path)); path->max = open ? (int)n : 0; return open; }
static bool anim_quote_interaction_path(int64_t a, int64_t t, AnimPath* path) { assert(a == 1 && t == DOOR); return steps(path, 4); }
static bool anim_preview_interaction_path(int64_t a, int64_t t, AnimPath* path) { (void)a; (void)t; (void)path; assert(!"logs each time"); return false; }
static bool anim_preview_full_path(int64_t a, int64_t to, int64_t attack, AnimPath* path)
{ assert(a == 1); return steps(path, to - 100 - (attack != OBJ_HANDLE_NULL)); }
static bool location_in_dir(int64_t loc, int rot, int64_t* out) { (void)rot; *out = loc + 1; return true; }
static bool tactical_active(void) { return turns; }
static bool native_panel(void) { return panel; }
static bool tactical_preview_over_hud(void) { return over_hud; }
static const char* tactical_text(int n) { static const char* names[] = { "Move", "Attack", "Out of range", "No path" }; return names[n]; }
static const char* game_text(const char* t) { return t; }
static const char* spell_name(int n) { (void)n; return "Harm"; }
static int modern_spell_selected(void) { return 0; }
static const char* tr(const char* fr, const char* en) { (void)fr; return en; }
static int64_t item_wield_get(int64_t o, int slot) { (void)slot; return o; }
static bool intgame_firearms_requirement(int64_t o, int64_t w, char* text, size_t n) { (void)w; snprintf(text, n, "Needs a skill"); return o == 1; }
static void from_game(const char* s, char* d, size_t n) { snprintf(d, n, "%s", s); }
static bool pad_cursor_mode, locked;
static int64_t portrait, ahead, pad_target = 7;
static int mode; static float mouse_x = 10, mouse_y = 20, canvas_w = 800, canvas_h = 600;
static int hrp_iso_window_width_get(void) { return 800; }
static int hrp_iso_window_height_get(void) { return 600; }
static int intgame_mode_get(void) { return mode; }
static int64_t combat_input_actor(void) { return 1; }
static int64_t modern_portrait_target(void) { return portrait; }
static bool pad_target_valid(int64_t a) { assert(a == 1); return locked; }
static int64_t pad_front_target(int64_t a) { assert(a == 1); return ahead; }
static int aimed_x;
static bool modern_combat_preview_at(ModernCombatPreview* p, int x, int y, int64_t target) { (void)y; aimed_x = x; p->target = target; return true; }
""" + pad_preview + refusal + r"""
static bool quote(ModernCombatPreview* p, int target, int64_t location, int step, bool through)
{
    int target_type = target; int64_t from = 100; bool needs_path = false;
    *p = (ModernCombatPreview){ .actor = 1, .target = target, .location = location, .step_cost = step };
    (void)through;
""" + quote + r"""
    return true;
}
static bool description_above(float needed, float height) { struct { float h; } content = { height }; return """ + above + r"""; }
static int spent(int64_t actor) { bool preview = """ + shown + r"""; int cost = """ + cost + r"""; return cost; }
static int64_t pad(void) { ModernCombatPreview p = { 0 }; return pad_combat_preview(&p) ? p.target : -1; }
static const char* named(int kind) { ModernCombatPreview value = { .kind = kind }, *p = &value; const char* object = "Door"; return """ + label + r"""; }
int main(void)
{
    ModernCombatPreview p;
    for (int step = 1; step <= 2; step++) {
        assert(quote(&p, DOOR, 105, step, false) && p.reachable && p.kind == 3 && p.cost == 2 + 4 * step && p.count == 5);
        /* An item is taken from its own tile. */
        assert(quote(&p, ITEM, 103, step, false) && p.kind == 3 && p.cost == 1 + 3 * step);
        assert(quote(&p, ITEM, 100, step, false) && p.reachable && p.cost == 1 && !p.count);
        assert(quote(&p, GROUND, 103, step, true) && p.kind == 0 && p.cost == 3 * step);
    }
    /* Nothing is promised for a wall, an inspection or the tile the character stands on. */
    assert(!quote(&p, WALL, 103, 2, false));
    alt = true; assert(!quote(&p, DOOR, 105, 2, false)); alt = false;
    assert(!quote(&p, GROUND, 100, 2, true));
    open = false; assert(quote(&p, DOOR, 105, 2, false) && !p.reachable); open = true;

    /* In real time a short description fits the bar; in turns the bar belongs to the points. */
    assert(!description_above(50, 60) && description_above(70, 60));
    turns = true; assert(description_above(50, 60) && description_above(70, 60));

    /* Only an order that can be given spends points, those of whoever acts; the bar says why not. */
    tactical_preview = p = (ModernCombatPreview){ .actor = 1, .cost = 4, .reachable = true, .resources = true, .affordable = true, .in_range = true };
    assert(spent(1) == 4 && !spent(2) && !tactical_refusal(&p));
    over_hud = true; assert(!spent(1)); over_hud = false;
    p.affordable = false; assert(!strcmp(tactical_refusal(&p), "Insufficient AP"));
    p.resources = false; assert(!strcmp(tactical_refusal(&p), "Insufficient fatigue"));
    tactical_preview.resources = false; assert(!spent(1)); tactical_preview.resources = true;
    p.reachable = false; assert(!strcmp(tactical_refusal(&p), "No path"));
    p.blocked = true; assert(!strcmp(tactical_refusal(&p), "Line of sight blocked"));
    p.in_range = false; assert(!strcmp(tactical_refusal(&p), "Out of range"));
    p.skill_blocked = true; assert(!strcmp(tactical_refusal(&p), "Needs a skill"));
    tactical_preview.reachable = false; assert(!spent(1));

    /* A controller quotes what Confirm acts on: a portrait, the locked target, the pointer or what is ahead. */
    assert(pad() == -1); ahead = DOOR; assert(pad() == DOOR);
    locked = true; assert(pad() == 7); portrait = 5; assert(pad() == 5); portrait = 0; locked = false;
    pad_cursor_mode = true; assert(pad() == 0 && aimed_x == 10); pad_cursor_mode = false;
    mode = INTGAME_MODE_SPELL; assert(pad() == 0); mode = INTGAME_MODE_MAIN;
    assert(!strcmp(named(0), "Move") && !strcmp(named(1), "Attack") && !strcmp(named(2), "Harm") && !strcmp(named(3), "Door"));
    puts("PASS: points stay in the bar and every order shown has its cost");
}
"""

with tempfile.TemporaryDirectory(prefix="arcanum-cost-quote-") as directory:
    path = Path(directory)
    (path / "test.c").write_text(code, encoding="utf-8")
    cc = shlex.split(os.environ.get("CC", "cc"))
    subprocess.run([*cc, "-std=c17", "-Wall", "-Wextra", "-Werror", "-Wno-unused-function", "test.c", "-o", "test"], cwd=path, check=True)
    subprocess.run([path / "test"], cwd=path, check=True)
