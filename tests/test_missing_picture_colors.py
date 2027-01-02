"""A picture that cannot be loaded has no colors: nothing may use them."""
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1] / 'source'

# The result of every request for the data of a picture is checked. Without the picture the data is not filled in.
for folder in ('src/game', 'src/ui', 'first_party/tig/src'):
    for path in sorted((ROOT / folder).iterdir()):
        if path.suffix in ('.c', '.inc'):
            for number, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
                assert not re.match(r'\s*tig_art_anim_data\(', line), f'{path.name}:{number} ignores a missing picture'

text = (ROOT / 'src/game/light.c').read_text(encoding='utf-8')
functions = ''
for signature in ('void sub_4DE4D0(Light* light)', 'void sub_4DE390(Light* light)'):
    start = text.index(signature + '\n{')
    functions += 'static ' + text[start:text.index('\n}\n', start) + 3]

code = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define TIG_OK 0
enum { LF_INDOOR = 1, LF_OUTDOOR = 2, TIG_PALETTE_MODIFY_TINT = 1 };
typedef unsigned int tig_color_t;
typedef struct { tig_color_t colors[256]; } TigPalette;
typedef struct { TigPalette* palette1; } TigArtAnimData;
typedef struct { int flags; tig_color_t tint_color; TigPalette *src_palette, *dst_palette; } TigPaletteModifyInfo;
typedef struct { int flags; int art_id; uint8_t r, g, b; tig_color_t tint_color; TigPalette* palette; } Light;
static TigPalette picture;
static int palettes;
static tig_color_t tig_color_make(int r, int g, int b) { return (tig_color_t)(r << 16 | g << 8 | b); }
static int tig_color_get_red(tig_color_t c) { return c >> 16 & 255; }
static int tig_color_get_green(tig_color_t c) { return c >> 8 & 255; }
static int tig_color_get_blue(tig_color_t c) { return c & 255; }
static tig_color_t light_get_indoor_color(void) { return 0x102030; }
static tig_color_t light_get_outdoor_color(void) { return 0xFFFFFF; }
static TigPalette* tig_palette_create(void) { palettes++; return calloc(1, sizeof(TigPalette)); }
static void tig_palette_destroy(TigPalette* palette) { palettes--; free(palette); }
/* As in the game: a missing picture leaves the data as it was. */
static int tig_art_anim_data(int art_id, TigArtAnimData* data)
{
    if (art_id == 0) { memset(data, 0x11, sizeof(*data)); return 1; }
    data->palette1 = &picture;
    return TIG_OK;
}
static void tig_palette_modify(const TigPaletteModifyInfo* info) { *info->dst_palette = *info->src_palette; }
static void sub_4DE4D0(Light* light);
''' + functions + r'''
int main(void)
{
    picture.colors[5] = 77;
    Light light = { .art_id = 1, .r = 200, .g = 100, .b = 50 };
    sub_4DE390(&light);
    assert(light.palette != NULL && light.palette->colors[5] == 77 && light.tint_color == 0xC86432);
    light.art_id = 0;
    sub_4DE390(&light);
    assert(light.palette == NULL && palettes == 0 && light.tint_color == 0xC86432);
    sub_4DE390(&light);
    light.flags = LF_INDOOR;
    sub_4DE390(&light);
    assert(light.palette == NULL && palettes == 0 && light.r == 0x10);
    light.art_id = 1;
    sub_4DE390(&light);
    assert(light.palette != NULL && palettes == 1);
    light.flags = LF_OUTDOOR;
    sub_4DE390(&light);
    assert(light.palette == NULL && palettes == 0);
    puts("PASS: lights, spells and broken items without their picture have no colors, and nothing reads them");
}
'''
with tempfile.TemporaryDirectory(prefix='renaissance-picture-colors-') as temporary:
    source, program = Path(temporary) / 'test.c', Path(temporary) / 'test'
    source.write_text(code, encoding='utf-8')
    subprocess.run([*shlex.split(os.environ.get('CC', 'cc')), '-std=c11', '-Wall', '-Wextra', '-Werror',
                    str(source), '-o', str(program)], check=True)
    subprocess.run([str(program)], check=True)
