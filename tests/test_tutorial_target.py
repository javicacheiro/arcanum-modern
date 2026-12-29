#!/usr/bin/env python3
"""The tutorial's lesson on opponents' portraits: highlight, completion and place in the fight."""
from pathlib import Path
import os
import shlex
import subprocess
import tempfile

ui = Path(__file__).resolve().parents[1] / "source/src/ui"
lessons = (ui / "modern_tutorial_lessons.inc").read_text(encoding="utf-8")
steps = (ui / "modern_tutorial.inc").read_text(encoding="utf-8")
steps = steps[steps.index("enum TutorialStep {"):]
steps = steps[:steps.index("\n};") + 3] + "\n"


def function(signature):
    start = lessons.index(signature)
    return lessons[start:lessons.index("\n}", start) + 3]


start = lessons.index("    bool defeated=")
follow = lessons[start:lessons.index("\n", start) + 1]
start = lessons.index("        int next=defeated?")
follow += lessons[start:lessons.index("        tutorial_voice_stop();", start)]

code = r"""
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
typedef struct { int action; } Button;
static Button buttons[8];
static int button_count;
static int64_t order[20];
static int64_t tactical_order_actor(int i) { return i < 20 ? order[i] : 0; }
static bool portrait_target_hostile(int64_t obj, int64_t actor) { assert(actor == 1); return obj >= 10; }
static bool wolves;
static bool tutorial_wolves_defeated(void) { return wolves; }
""" + steps + "static enum TutorialStep tutorial_step;\n" \
    + function("static int tutorial_target_portrait(int64_t viewer)") \
    + function("static bool tutorial_target_done(bool* seen,int64_t pointed)") + r"""
static int next_step(enum TutorialStep step)
{
    tutorial_step = step;
""" + follow + r"""
    return next;
}
int main(void)
{
    /* Saved tutorials keep their step numbers. */
    assert(TUTORIAL_FIGHT == 29 && TUTORIAL_DONE == 33 && TUTORIAL_PORTRAIT == 35 && TUTORIAL_TARGET == 36);
    assert(next_step(TUTORIAL_TURN) == TUTORIAL_TARGET && next_step(TUTORIAL_TARGET) == TUTORIAL_AI);
    assert(next_step(TUTORIAL_AI) == TUTORIAL_LOG && next_step(TUTORIAL_FIGHT) == TUTORIAL_TURN);
    wolves = true;
    assert(next_step(TUTORIAL_TURN) == TUTORIAL_DONE && next_step(TUTORIAL_TARGET) == TUTORIAL_DONE);
    assert(next_step(TUTORIAL_PORTRAIT) == TUTORIAL_SPELLS);

    /* The first opponent on the visible page, past the party's own portraits. */
    order[0] = 1; order[1] = 2; order[2] = 10; order[3] = 11; order[12] = 12;
    buttons[0].action = 1100; buttons[1].action = 1200; buttons[2].action = 1201; buttons[3].action = 1202; buttons[4].action = 1203;
    button_count = 5; assert(tutorial_target_portrait(1) == 1202);
    buttons[1].action = 1212; assert(tutorial_target_portrait(1) == 1212);
    button_count = 1; assert(tutorial_target_portrait(1) == -1);
    button_count = 5; assert(tutorial_target_portrait(0) == -1);

    /* The advice stays while the portrait is being looked at. */
    bool seen = false;
    assert(!tutorial_target_done(&seen, 0) && !tutorial_target_done(&seen, 10) && !tutorial_target_done(&seen, 10));
    assert(tutorial_target_done(&seen, 0));
    puts("PASS: portrait lesson order, highlight and completion");
}
"""
with tempfile.TemporaryDirectory(prefix="arcanum-tutorial-target-") as directory:
    path = Path(directory)
    (path / "test.c").write_text(code, encoding="utf-8")
    subprocess.run([*shlex.split(os.environ.get("CC", "cc")), "-std=c17", "-Wall", "-Wextra", "-Werror",
                    str(path / "test.c"), "-o", str(path / "test")], check=True)
    subprocess.run([str(path / "test")], check=True)
