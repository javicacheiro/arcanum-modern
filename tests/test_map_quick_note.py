#!/usr/bin/env python3
"""Middle-click and Ctrl + click open a note without touching the route."""
import os
from pathlib import Path
import shlex
import subprocess
import tempfile

source = (Path(__file__).resolve().parents[1] / "source/src/ui/modern_panels.inc").read_text(encoding="utf-8")
body = source[source.index("static void memo_place("):source.index("static bool panels_event(SDL_Event* event)\n{")]
events = source[source.index("static bool panels_event(SDL_Event* event)\n{"):]
order = [events.index(name) for name in ("memo_menu_event(event)", "memo_event(event)", "memo_quick_event(event)", "map_drag_event(")]
assert order == sorted(order)

# A controller places a note from the Note menu: its Confirm on the map is a plain
# left click, which the shortcut lets through to the placement below it.
gamepad = (Path(__file__).resolve().parents[1] / "source/src/ui/modern_gamepad_ui.inc").read_text(encoding="utf-8")
confirm = gamepad[gamepad.index("static void pad_activate_focus("):gamepad.index("static void pad_cancel(")]
start = gamepad.index("static void pad_map_note(void)\n{")
pad_note = gamepad[start:gamepad.index("\n}\n", start) + 3]
assert "native_panel()==3 && memo_edit<0 && !memo_menu_open && (pressed&PAD_BUTTON(SDL_GAMEPAD_BUTTON_WEST))" in gamepad
assert "point.button.button=SDL_BUTTON_LEFT" in confirm and "panels_event(&point)" in confirm
assert events.index("memo_quick_event(event)") < events.index("memo_place(mouse_x,mouse_y);")
# The mouse shortcut is not advertised to a controller.
assert "else if(!gamepad.active && memo_edit<0 && inside(note_button,mouse_x,mouse_y))" in source

code = r"""
#include <assert.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
typedef unsigned long long Uint64;
enum { SDL_EVENT_MOUSE_BUTTON_DOWN = 1, SDL_EVENT_MOUSE_BUTTON_UP, SDL_EVENT_MOUSE_MOTION,
    SDL_BUTTON_LEFT = 1, SDL_BUTTON_MIDDLE, SDL_BUTTON_RIGHT, SDL_KMOD_CTRL = 1, SDL_KMOD_SHIFT };
typedef struct { int type; struct { int button; } button; } SDL_Event;
typedef struct { float x, y, w, h; } SDL_FRect;
typedef struct { int mode, map, townmap, x, y; bool precise; int west, south; char text[241]; } MapMemo;
typedef struct { int mode, map, townmap, offset_x, offset_y, width, height; bool moving; } ModernMap;
static ModernMap memo_map_state = { 2, 7, 9, 1000, 500, 400, 200, false };
static SDL_FRect memo_map_rect = { 100, 100, 800, 400 };
static MapMemo memo_draft;
static int memo_quick_button, memo_edit = -1, map_memo_count, mods, button_at = -1;
static float memo_quick_x, memo_quick_y, mouse_x, mouse_y;
static bool memo_placing, map_pressed, map_dragged;
static char message_text[128];
static Uint64 message_time;
static const char* tr(const char* fr, const char* en) { (void)fr; return en; }
static Uint64 SDL_GetTicks(void) { return 5; }
static void SDL_strlcpy(char* d, const char* s, size_t n) { snprintf(d, n, "%s", s); }
static int SDL_GetModState(void) { return mods; }
static bool inside(SDL_FRect r, float x, float y) { return x >= r.x && y >= r.y && x < r.x + r.w && y < r.y + r.h; }
static int hit(float x, float y) { (void)x; (void)y; return button_at; }
static void memo_focus(int index) { assert(index == 64); memo_edit = index; }
static bool pad_cursor_mode;static int pending_action = -1;
""" + body + pad_note + r"""
static bool send(int type, int button, float x, float y)
{ mouse_x = x; mouse_y = y; SDL_Event e = { type, { button } }; return memo_quick_event(&e); }
static bool click(int button, float x, float y)
{
    /* The middle button is shared with panning, which must see it too. */
    bool taken = send(SDL_EVENT_MOUSE_BUTTON_DOWN, button, x, y);
    assert(send(SDL_EVENT_MOUSE_BUTTON_UP, button, x + 2, y) == taken && !memo_quick_button);
    assert(button != SDL_BUTTON_MIDDLE || !taken);
    bool opened = memo_edit == 64; memo_edit = -1;
    return opened;
}
int main(void)
{
    assert(click(SDL_BUTTON_MIDDLE, 300, 200));
    assert(memo_draft.x == 1100 && memo_draft.y == 550 && memo_draft.mode == 2 && memo_draft.map == 7 && memo_draft.townmap == 9 && !memo_draft.precise);
    mods = SDL_KMOD_CTRL; assert(click(SDL_BUTTON_LEFT, 500, 300) && memo_draft.x == 1200 && memo_draft.y == 600);
    /* Releasing Ctrl first must not turn the click into a route point. */
    assert(send(SDL_EVENT_MOUSE_BUTTON_DOWN, SDL_BUTTON_LEFT, 300, 200)); mods = 0;
    assert(send(SDL_EVENT_MOUSE_BUTTON_UP, SDL_BUTTON_LEFT, 300, 200) && memo_edit == 64); memo_edit = -1;
    /* Plain, Shift and right clicks still belong to the route. */
    mods = SDL_KMOD_SHIFT; assert(!click(SDL_BUTTON_LEFT, 300, 200) && !click(SDL_BUTTON_RIGHT, 300, 200));
    mods = SDL_KMOD_CTRL; assert(!send(SDL_EVENT_MOUSE_BUTTON_DOWN, SDL_BUTTON_RIGHT, 300, 200)); mods = 0;
    /* A drag is not a click; other buttons wait for the release. */
    assert(!send(SDL_EVENT_MOUSE_BUTTON_DOWN, SDL_BUTTON_MIDDLE, 300, 200) && send(SDL_EVENT_MOUSE_BUTTON_DOWN, SDL_BUTTON_LEFT, 300, 200));
    assert(!send(SDL_EVENT_MOUSE_MOTION, 0, 340, 200) && !send(SDL_EVENT_MOUSE_BUTTON_UP, SDL_BUTTON_MIDDLE, 340, 200) && memo_edit < 0);
    /* Neither is a drag that comes back to where it started. */
    send(SDL_EVENT_MOUSE_BUTTON_DOWN, SDL_BUTTON_MIDDLE, 300, 200); map_dragged = true;
    send(SDL_EVENT_MOUSE_BUTTON_UP, SDL_BUTTON_MIDDLE, 300, 200); assert(memo_edit < 0 && !memo_quick_button);
    /* An earlier pan does not block the next note. */
    mods = SDL_KMOD_CTRL; assert(map_dragged && click(SDL_BUTTON_LEFT, 300, 200)); mods = 0;
    /* Outside the map, over a control or a note, while panning, moving or editing. */
    assert(!click(SDL_BUTTON_MIDDLE, 50, 200));
    button_at = 2203; assert(!click(SDL_BUTTON_MIDDLE, 300, 200)); button_at = -1;
    map_pressed = true; assert(!click(SDL_BUTTON_MIDDLE, 300, 200)); map_pressed = false;
    memo_map_state.moving = true; assert(!click(SDL_BUTTON_MIDDLE, 300, 200)); memo_map_state.moving = false;
    memo_edit = 3; assert(!send(SDL_EVENT_MOUSE_BUTTON_DOWN, SDL_BUTTON_MIDDLE, 300, 200)); memo_edit = -1;
    memo_placing = true; assert(!click(SDL_BUTTON_LEFT, 300, 200) && memo_placing);
    assert(click(SDL_BUTTON_MIDDLE, 300, 200) && !memo_placing);
    map_memo_count = 64; assert(!click(SDL_BUTTON_MIDDLE, 300, 200) && strstr(message_text, "64 notes") && message_time == 5);
    /* A controller: X brings the pointer to the map, then writes there; on a note it opens it. */
    mouse_x = mouse_y = 0; memo_edit = -1; map_memo_count = 0; button_at = -1; memo_map_state.moving = false;
    pad_map_note(); assert(pad_cursor_mode && mouse_x == 500 && mouse_y == 300 && memo_edit < 0);
    mouse_x = 300; mouse_y = 200; pad_map_note(); assert(memo_edit == 64); memo_edit = -1;
    button_at = 2203; pad_map_note(); assert(memo_edit < 0 && pending_action == 2203); pending_action = -1;
    button_at = 740; pad_map_note(); assert(memo_edit < 0 && pending_action < 0); button_at = -1;
    mouse_x = 20; pad_map_note(); assert(memo_edit < 0 && mouse_x == 500);
    map_memo_count = 64; pad_map_note(); assert(memo_edit < 0 && strstr(message_text, "64")); map_memo_count = 0;
    memo_map_state.moving = true; pad_map_note(); assert(memo_edit < 0);
    puts("PASS: middle-click and Ctrl + click notes; route clicks, drags, controls, travel, editing and the limit respected");
}
"""

with tempfile.TemporaryDirectory(prefix="arcanum-quick-note-") as directory:
    path = Path(directory)
    (path / "test.c").write_text(code, encoding="utf-8")
    cc = shlex.split(os.environ.get("CC", "cc"))
    subprocess.run([*cc, "-std=c17", "-Wall", "-Wextra", "-Werror", "test.c", "-o", "test"], cwd=path, check=True)
    subprocess.run([path / "test"], cwd=path, check=True)
