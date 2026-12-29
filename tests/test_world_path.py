#!/usr/bin/env python3
"""Search the whole world map around long obstacles using production C, and read the drawn route."""
from pathlib import Path
import os, shlex, subprocess, tempfile

root = Path(__file__).resolve().parents[1]
path = (root / 'source/src/game/path.c').read_text()
ui = (root / 'source/src/ui/wmap_ui.c').read_text()
header = (root / 'source/src/ui/wmap_ui.h').read_text()
info = (root / 'source/src/game/path.h').read_text()


def function(source, start):
    begin = source.index(start)
    return source[begin:source.index('\n}\n', begin) + 3]


code = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <stdio.h>
#define SECTOR_X(a) ((int64_t)(a) & 0x3FFFFFF)
#define SECTOR_Y(a) (((int64_t)(a) >> 26) & 0x3FFFFFF)
#define SECTOR_MAKE(x, y) ((x) | ((y) << 26))
enum { SIZE = 300 };
static char closed[SIZE][SIZE], bridge[SIZE][SIZE], script[SIZE][SIZE];
static int64_t at(int64_t x, int64_t y) { return SECTOR_MAKE(x, y); }
static void sector_limits_get(int64_t* x, int64_t* y) { *x = SIZE; *y = SIZE; }
static bool sector_in_dir(int64_t sec, int rot, int64_t* next)
{
    static const int dx[] = { 0, -1, -1, -1, 0, 1, 1, 1 }, dy[] = { -1, -1, 0, 1, 1, 1, 0, -1 };
    int64_t x = SECTOR_X(sec) + dx[rot], y = SECTOR_Y(sec) + dy[rot];
    if (x < 0 || y < 0 || x >= SIZE || y >= SIZE) return false;
    *next = at(x, y);
    return true;
}
static int sector_rot(int64_t a, int64_t b)
{
    int64_t next;
    int best = 0, distance = 1 << 30;
    for (int rot = 0; rot < 8; rot++) {
        if (!sector_in_dir(a, rot, &next)) continue;
        int dx = abs((int)(SECTOR_X(next) - SECTOR_X(b))), dy = abs((int)(SECTOR_Y(next) - SECTOR_Y(b)));
        int d = (dx > dy ? dx : dy) * 1000 + dx + dy;
        if (d < distance) { distance = d; best = rot; }
    }
    return best;
}
static int terrain_reads;
static bool terrain_is_blocked(int64_t sec) { terrain_reads++; return closed[SECTOR_Y(sec)][SECTOR_X(sec)]; }
static bool sector_is_blocked(int64_t sec) { return script[SECTOR_Y(sec)][SECTOR_X(sec)]; }
static bool sector_exists(int64_t sec) { return bridge[SECTOR_Y(sec)][SECTOR_X(sec)]; }
static int sector_files_get(int64_t** ids)
{
    int count = 0;
    *ids = malloc((SIZE * SIZE + 1) * sizeof(**ids));
    (*ids)[count++] = at(SIZE + 5, 3); /* Outside the map. */
    for (int y = 0; y < SIZE; y++) for (int x = 0; x < SIZE; x++) if (bridge[y][x]) (*ids)[count++] = at(x, y);
    return count;
}
''' + info[info.index('typedef struct WmapPathInfo'):info.index('} WmapPathInfo;') + 15] + r'''
/* The original search around an obstacle never helps here. */
static int sub_420900(WmapPathInfo* path_info) { (void)path_info; return 0; }
int wmap_path_search(WmapPathInfo* path_info, const int64_t* targets, int count);
''' + (root / 'source/src/game/modern_world_path.inc').read_text() \
    + function(path, 'int wmap_path_make_direct(') + function(path, 'int wmap_path_make(') \
    + header[header.index('typedef struct ModernMapPoint'):header.index('int modern_map_travel_route(')] + r'''
typedef struct { int x, y; } WmapCoords;
typedef struct { int start, steps; } WmapRouteWaypoint;
typedef struct { int length; WmapRouteWaypoint waypoints[3]; } WmapRoute;
enum { WMAP_ROUTE_TYPE_WORLD, WMAP_UI_MODE_WORLD = 0, WMAP_UI_MODE_TOWN };
static WmapRoute wmap_ui_routes[1];
static struct { WmapCoords field_3C; } wmap_ui_mode_info[1];
static bool wmap_ui_created = true;
static int wmap_ui_mode, dword_65E968;
static int8_t byte_64E828[5000];
static void sub_561800(WmapCoords* c, int64_t* loc) { *loc = at(SIZE - c->x, c->y); }
static void sub_561490(int64_t loc, WmapCoords* c) { *c = (WmapCoords) { SIZE - (int)SECTOR_X(loc), (int)SECTOR_Y(loc) }; }
static int64_t sector_id_from_loc(int64_t loc) { return loc; }
static int64_t sector_loc_from_id(int64_t id) { return id; }
''' + function(ui, 'int modern_map_travel_route(') + r'''
static int8_t rotations[5000];
static int go(int64_t from, int64_t to, int capacity)
{
    WmapPathInfo p = { .from = from, .to = to, .max_rotations = capacity, .rotations = rotations };
    int steps = wmap_path_make(&p);
    for (int i = 0; i < steps; i++) {
        assert(sector_in_dir(from, rotations[i], &from) && !sector_is_blocked(from));
        assert(!closed[SECTOR_Y(from)][SECTOR_X(from)] || sector_exists(from));
    }
    assert(!steps || (from == to && steps <= capacity));
    return steps;
}
static void clear(void)
{
    memset(closed, 0, sizeof(closed)); memset(bridge, 0, sizeof(bridge)); memset(script, 0, sizeof(script));
    wmap_path_reset();
}
int main(void)
{
    /* An open journey stays with the original search. */
    clear(); assert(go(at(20, 50), at(120, 50), 5000) == 100 && world_sectors == NULL);
    terrain_reads = 0;
    /* A river across the map with one bridge, far from the straight way. */
    for (int y = 0; y < SIZE; y++) closed[y][100] = 1;
    bridge[250][100] = 1;
    assert(go(at(20, 50), at(120, 50), 5000) == 400);
    assert(terrain_reads < SIZE * SIZE + 1000); /* Read once, */
    int reads = terrain_reads;
    assert(go(at(20, 50), at(120, 50), 399) == 0 && go(at(20, 60), at(120, 60), 5000) == 380);
    assert(terrain_reads - reads < 1000); /* then kept while the map is open. */
    /* A script closes the bridge during the game, and opens it again. */
    script[250][100] = 1; assert(go(at(20, 50), at(120, 50), 5000) == 0);
    script[250][100] = 0; assert(go(at(20, 50), at(120, 50), 5000) == 400);
    /* The nearest of several neighbouring destinations. */
    int64_t targets[] = { at(120, 50), at(121, 50), at(119, 52) };
    WmapPathInfo p = { .from = at(20, 50), .max_rotations = 5000, .rotations = rotations };
    assert(wmap_path_search(&p, targets, 3) == 398 && p.to == targets[2]);
    assert(wmap_path_search(&p, targets, 0) == 0);
    /* An island, water itself, and places outside the map. */
    for (int i = 200; i <= 210; i++) closed[200][i] = closed[210][i] = closed[i][200] = closed[i][210] = 1;
    wmap_path_reset();
    assert(go(at(20, 50), at(205, 205), 5000) == 0 && go(at(205, 205), at(20, 50), 5000) == 0);
    assert(go(at(20, 50), at(100, 40), 5000) == 0);
    p.to = targets[0] = at(SIZE + 1, 5); assert(wmap_path_search(&p, targets, 1) == 0);
    wmap_path_reset();

    /* The drawn line: here, each turn, the destination. */
    clear();
    ModernMapPoint points[10];
    wmap_ui_mode_info[0].field_3C = (WmapCoords) { 200, 50 };
    assert(modern_map_travel_route(points, 10) == 0);
    for (int i = 0; i < 30; i++) byte_64E828[i] = i < 10 ? 2 : 4;
    wmap_ui_routes[0] = (WmapRoute) { 2, { { 0, 20 }, { 20, 10 } } };
    assert(modern_map_travel_route(points, 10) == 3);
    assert(points[0].x == 200 && points[0].y == 50 && points[1].x == 210 && points[1].y == 50);
    assert(points[2].x == 210 && points[2].y == 70);
    assert(modern_map_travel_route(points, 2) == 2 && modern_map_travel_route(points, 1) == 0);
    /* On the way, only what is left. */
    dword_65E968 = 15; wmap_ui_mode_info[0].field_3C = (WmapCoords) { 210, 55 };
    assert(modern_map_travel_route(points, 10) == 2 && points[1].x == 210 && points[1].y == 70);
    wmap_ui_mode = WMAP_UI_MODE_TOWN; assert(modern_map_travel_route(points, 10) == 0);
    puts("PASS: far bridges, scripted closures, nearest destination, islands, step limit, one terrain read and drawn turns");
    return 0;
}
'''
with tempfile.TemporaryDirectory(prefix='arcanum-world-path-') as directory:
    folder = Path(directory)
    (folder / 'test.c').write_text(code)
    subprocess.run([*shlex.split(os.environ.get('CC', 'cc')), '-std=c17', '-Wall', '-Wextra', '-Werror',
                    str(folder / 'test.c'), '-o', str(folder / 'test')], check=True)
    subprocess.run([str(folder / 'test')], check=True)
