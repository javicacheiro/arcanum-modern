"""Conversations recognize places that have no town map, or that lie just outside of it."""
import os
from pathlib import Path
import shlex
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1] / 'source'


def function(path, signature):
    """The production function that starts with this line."""
    text = (ROOT / path).read_text(encoding='utf-8')
    start = text.index(signature + '\n{')
    return text[start:text.index('\n}\n', start) + 3]


assert (ROOT / 'src/game/dialog.c').read_text(encoding='utf-8').count('area_of_object_in_dialog(a1->pc_obj)') == 2

code = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#define AREA_UNKNOWN 0
#define TOWNMAP_NONE 0
#define OBJ_HANDLE_NULL 0
#define OBJ_F_LOCATION 1
#define MAP_TYPE_START_MAP 1
enum { WORLD = 1, CAVE = 2, HOUSE = 3, PC = 7 };
static int current_map = WORLD;
static int64_t pc_location;
/* 1 is a town, 2 lies just outside of its town map, 3 has no town map, 4 is hidden. */
static int num_areas = 5;
static const int64_t places[] = { 0, 1000, 5000, 9000, 9500 };
static int area_radiuses[] = { 0, 320, 320, 320, -64 };
static int64_t location_dist(int64_t a, int64_t b) { return llabs(a - b); }
static int64_t area_get_location(int area) { return places[area]; }
static int64_t sector_id_from_loc(int64_t loc) { return loc / 64; }
static int townmap_get(int64_t sector)
{
    return sector >= 1000 / 64 - 2 && sector <= 1000 / 64 + 2 ? 11 : sector > 5000 / 64 && sector <= 5000 / 64 + 3 ? 12 : TOWNMAP_NONE;
}
static int map_current_map(void) { return current_map; }
static int map_by_type(int type) { return WORLD; }
static bool map_get_area(int map, int* area) { *area = map == CAVE ? 4 : AREA_UNKNOWN; return true; }
static int64_t obj_field_int64_get(int64_t obj, int field) { assert(obj == PC); return pc_location; }
''' + ''.join('static ' + function('src/game/area.c', name) for name in (
    'int get_nearest_area(int64_t loc)', 'int area_get_nearest_area_in_range(int64_t loc, bool safe)', 'int area_from_loc(int64_t loc)',
    'int area_of_object(int64_t obj)', 'int area_of_object_in_dialog(int64_t obj)')) + r'''
static void at(int64_t location, int elsewhere, int dialog)
{
    pc_location = location;
    assert(area_of_object(PC) == elsewhere);
    assert(area_of_object_in_dialog(PC) == dialog);
}
int main(void)
{
    at(1000, 1, 1);
    at(1000 + 300, AREA_UNKNOWN, AREA_UNKNOWN);   /* outside of a town nothing changes */
    at(5000, AREA_UNKNOWN, 2);
    at(5000 + 130, AREA_UNKNOWN, 2);              /* in its streets */
    at(5000 + 320, AREA_UNKNOWN, AREA_UNKNOWN);
    at(9000, AREA_UNKNOWN, 3);
    at(9000 - 319, AREA_UNKNOWN, 3);
    at(9000 - 320, AREA_UNKNOWN, AREA_UNKNOWN);
    at(9500, AREA_UNKNOWN, AREA_UNKNOWN);         /* hidden places have no radius */
    at(3000, AREA_UNKNOWN, AREA_UNKNOWN);
    current_map = CAVE;
    at(5000, 4, 4);
    current_map = HOUSE;
    at(5000, AREA_UNKNOWN, AREA_UNKNOWN);
    assert(area_of_object_in_dialog(OBJ_HANDLE_NULL) == AREA_UNKNOWN);
    puts("PASS: conversations recognize places without a town map, and nothing else changes");
}
'''
with tempfile.TemporaryDirectory(prefix='renaissance-place-conditions-') as temporary:
    source, program = Path(temporary) / 'test.c', Path(temporary) / 'test'
    source.write_text(code, encoding='utf-8')
    subprocess.run([*shlex.split(os.environ.get('CC', 'cc')), '-std=c11', '-Wall', '-Wextra', '-Werror',
                    '-Wno-unused-parameter', str(source), '-o', str(program)], check=True)
    subprocess.run([str(program)], check=True)
