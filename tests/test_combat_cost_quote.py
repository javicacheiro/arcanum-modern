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
label = re.search(r"    const char\* action=(.*?);\n", combat[start:], re.S)[1]

code = r"""
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define OBJ_HANDLE_NULL 0
enum { GROUND, DOOR, ITEM, WALL, LOG };
enum { TC_MOVE, TC_ATTACK };
typedef struct { int max; unsigned char rotations[200]; } AnimPath;
typedef struct { int64_t actor, target, location, path[201]; int kind, cost, count, step_cost; bool reachable; } ModernCombatPreview;
static bool alt, open = true, turns, tactical_has_preview = true, panel, over_hud;
static ModernCombatPreview tactical_preview;
enum { SDL_KMOD_ALT = 1 };
static bool tig_kb_get_modifier(int m) { assert(m == SDL_KMOD_ALT); return alt; }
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
static const char* tactical_text(int n) { return n == TC_MOVE ? "Move" : "Attack"; }
static const char* game_text(const char* t) { return t; }
static const char* spell_name(int n) { (void)n; return "Harm"; }
static int modern_spell_selected(void) { return 0; }
static bool quote(ModernCombatPreview* p, int target, int64_t location, int step, bool through)
{
    int target_type = target; int64_t from = 100; bool needs_path = false;
    *p = (ModernCombatPreview){ .actor = 1, .target = target, .location = location, .step_cost = step };
    (void)through;
""" + quote + r"""
    return true;
}
static bool description_above(float needed, float height) { struct { float h; } content = { height }; return """ + above + r"""; }
static bool after_shown(int64_t actor) { return """ + shown + r"""; }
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

    /* The points left are only shown for something that can be done, by whoever acts. */
    tactical_preview = (ModernCombatPreview){ .actor = 1, .reachable = true };
    assert(after_shown(1) && !after_shown(2));
    tactical_preview.reachable = false; assert(!after_shown(1));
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
