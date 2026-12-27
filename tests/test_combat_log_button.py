#!/usr/bin/env python3
"""The combat log has one button, its own title strip, in and out of turn-based combat."""
from pathlib import Path

ui = Path(__file__).resolve().parents[1] / 'source/src/ui'
combat = (ui / 'modern_combat.inc').read_text()


def function(source, signature):
    start = source.index(signature + '\n{')
    return source[start:source.index('\n}\n', start)]


# The turn-based panel has no second button.
content = function((ui / 'modern_combat_panel.inc').read_text(), 'static void draw_tactical_bottom_content(int64_t actor,bool ready,SDL_FRect content)')
assert '1106' not in content and 'TC_LOG' not in content
# Closed, the strip is the whole button. Open, only the close button remains.
draw = function(combat, 'static void draw_tactical_log(void)')
closed, opened = draw.split('        return;\n    }\n')
assert 'if(view==LOG_MINIMIZED) {' in closed and 'top_bar_control(r,1106,true);' in closed
assert closed.count('1106') == opened.count('1106') == 1
# Both states use the same frame and title position.
assert 'hud_panel(r);' in closed and 'hud_panel' not in opened
for part in (closed, opened):
    assert 'tactical_text(TC_LOG),(SDL_FRect){r.x+12,r.y+5,' in part
# The tutorial highlights whichever is shown, and the gamepad reaches it as a button.
assert 'target=1106;' in (ui / 'modern_tutorial_lessons.inc').read_text()
assert 'if(buttons[i].action==target && buttons[i].enabled)' in (ui / 'modern_tutorial_lessons.inc').read_text()
control = function((ui / 'modern_top_bar.inc').read_text(), 'static void top_bar_control(SDL_FRect r,int action,bool available)')
assert 'buttons[button_count++]=(Button){r,action,available};' in control
print('PASS: one combat log button, its title strip, tutorial target and gamepad focus')
