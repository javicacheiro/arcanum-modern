#!/usr/bin/env python3
"""Load pictures and DAT archives with the engine's own readers and refuse damaged ones."""
from pathlib import Path
import os
import re
import shlex
import struct
import subprocess
import sys
import tempfile
import zlib

root = Path(__file__).resolve().parents[1]
tig = root / "source/first_party/tig"
art = (tig / "src/art.c").read_text()
art_header = (tig / "include/tig/art.h").read_text()
database = (tig / "src/database.c").read_text()
database_header = (tig / "include/tig/database.h").read_text()
os.environ.update(ASAN_OPTIONS="exitcode=99", UBSAN_OPTIONS="exitcode=99")


def functions(source, names):
    found = []
    for name in names.split():
        match = re.search(rf"^(?:static )?\w+\*? {name}\([^;\n]*\)\n\{{.*?^\}}\n", source, re.M | re.S)
        assert match, name
        found.append(match.group())
    return "\n".join(found)


COMMON = r"""
#include <assert.h>
#include <ctype.h>
#include <limits.h>
#include <stdarg.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#define TIG_MAX_PATH 260
#define TIG_OK 0
#define TIG_ERR_GENERIC 5
#define MALLOC malloc
#define FREE free
#define STRDUP strdup
#define tig_debug_printf(...) ((void)0)
#define tig_debug_println(text) ((void)0)
"""

PICTURE = COMMON + r"""
typedef unsigned int tig_art_id_t;
typedef unsigned int tig_color_t;
typedef unsigned int tig_timestamp_t;
typedef FILE TigFile;
typedef struct { unsigned int colors[256]; } TigPalette;
typedef struct { int x, y, width, height; } TigRect;
typedef struct { int width, height; } TigVideoBuffer;
typedef struct { unsigned int flags; int width, height; tig_color_t color_key, background_color; } TigVideoBufferCreateInfo;
typedef struct { int flags; tig_art_id_t art_id; TigRect* src_rect; TigVideoBuffer* dst_video_buffer; TigRect* dst_rect; } TigArtBlitInfo;
enum { TIG_VIDEO_BUFFER_CREATE_COLOR_KEY = 1, TIG_VIDEO_BUFFER_CREATE_VIDEO_MEMORY = 2, TIG_VIDEO_BUFFER_CREATE_TEXTURE = 4 };
#define tig_file_fopen fopen
#define tig_file_fclose fclose
#define tig_file_fread fread
#define tig_file_fseek fseek
static int tig_file_filelength(TigFile* stream)
{
    long pos = ftell(stream), size;
    fseek(stream, 0, SEEK_END);
    size = ftell(stream);
    fseek(stream, pos, SEEK_SET);
    return (int)size;
}
static TigPalette* tig_palette_create(void) { return calloc(1, sizeof(TigPalette)); }
#define tig_palette_destroy free
#define tig_palette_system_memory_size() sizeof(TigPalette)
#define tig_color_index_of(color) (color)
#define tig_color_make(r, g, b) ((r) << 16 | (g) << 8 | (b))
static void sub_505000(tig_art_id_t art_id, TigPalette* src, TigPalette* dst) { (void)art_id; *dst = *src; }
static bool tig_art_mirroring_enabled, tig_art_hardware_accelerated;
static int tig_art_bits_per_pixel = 32, tig_art_bytes_per_pixel = 4, tig_art_available_video_memory, tig_art_available_system_memory;
""" + "\n".join(line for line in art.splitlines() if re.match(r"#define \w+ [\w ()+-]+$", line)) + "\n" + "\n".join(
    re.search(rf"^typedef enum {name} \{{.*?^\}} {name};", art_header, re.M | re.S).group()
    for name in ("TigArtType", "TigArtAnimFlags")) + "\n" + re.search(
    r"^typedef struct TigArtFrameData \{.*?^\} TigArtFrameData;", art_header, re.M | re.S).group() + r"""
typedef int art_size_t;
typedef struct { int num_frames; } TigArtAnimData;
""" + "\n".join(re.search(rf"^typedef struct {name} \{{.*?^\}} {name};", art, re.M | re.S).group()
                for name in ("TigArtFileFrameData", "TigArtHeader", "TigArtCacheEntry")) + r"""
static TigArtCacheEntry tig_art_cache_entries[1];
static int sub_51AA90(tig_art_id_t art_id) { (void)art_id; return 0; }
static int sub_51BE30(TigArtHeader* hdr);
static void sub_51BE50(TigFile* stream, TigArtHeader* hdr, TigPalette** palette_tbl);
static void sub_51BF20(TigArtHeader* hdr);
static bool art_read_header(TigArtHeader* hdr, TigFile* stream);
static int art_frame_bound(int frame, int num_frames);
static int art_frame_get(int cache_entry_index, tig_art_id_t art_id);
static int art_roof_piece_get(int cache_entry_index, tig_art_id_t art_id);
static int tig_art_id_flags_get(tig_art_id_t art_id);
static tig_art_id_t tig_art_id_flags_set(tig_art_id_t art_id, int value);
static tig_art_id_t tig_art_id_rotation_set(tig_art_id_t art_id, int value) { (void)value; return art_id; }
static tig_art_id_t tig_art_id_palette_set(tig_art_id_t art_id, int value);
static int tig_art_item_id_disposition_get(tig_art_id_t art_id) { (void)art_id; return 0; }
static int sub_504390(tig_art_id_t art_id) { (void)art_id; return 1; }
static int sub_504790(tig_art_id_t art_id) { (void)art_id; return 1; }
static int tig_art_anim_data(tig_art_id_t art_id, TigArtAnimData* data)
{
    (void)art_id;
    data->num_frames = tig_art_cache_entries[0].hdr.num_frames;
    return TIG_OK;
}
static int tig_video_buffer_create(TigVideoBufferCreateInfo* info, TigVideoBuffer** vb)
{
    *vb = malloc(sizeof(**vb));
    **vb = (TigVideoBuffer){ info->width, info->height };
    return TIG_OK;
}
static int tig_video_buffer_destroy(TigVideoBuffer* vb) { free(vb); return TIG_OK; }
static int art_blit(int cache_entry_index, TigArtBlitInfo* info)
{
    (void)cache_entry_index;
    assert(info->dst_video_buffer->width == info->dst_rect->width);
    assert(info->dst_video_buffer->height == info->dst_rect->height);
    return TIG_OK;
}
#define sub_5059F0 art_blit
""" + functions(art, "tig_art_type tig_art_id_frame_get tig_art_id_frame_set tig_art_id_rotation_get "
                "tig_art_id_flags_get tig_art_id_flags_set tig_art_id_palette_get tig_art_id_palette_set "
                "tig_art_roof_id_piece_get tig_art_roof_id_piece_set "
                "art_frame_bound art_frame_get art_roof_piece_get tig_art_frame_data art_get_video_buffer sub_51B710 sub_51BE30 sub_51BE50 "
                "sub_51BF20 art_read_header") + r"""
int main(int argc, char** argv)
{
    TigArtCacheEntry* entry = &tig_art_cache_entries[0];
    TigArtFrameData data;
    art_size_t size;
    if (argc != 3) return 2;

    bool roof = argv[1][0] == 'r';
    tig_art_id_t art_id = (tig_art_id_t)(roof ? TIG_ART_TYPE_ROOF : TIG_ART_TYPE_SCENERY) << ART_ID_TYPE_SHIFT;
    if (sub_51B710(art_id, argv[2], &entry->hdr, entry->palette_tbl, 0, &size) != TIG_OK) return 1;

    TigArtHeader* hdr = &entry->hdr;
    unsigned long sum = 0;
    for (int rotation = 0; rotation < sub_51BE30(hdr); rotation++) {
        int offset = 0;
        for (int frame = 0; frame < hdr->num_frames; frame++) {
            int cnt = hdr->frames_tbl[rotation][frame].width * hdr->frames_tbl[rotation][frame].height;
            for (int index = 0; index < cnt; index++) sum = sum * 31 + hdr->pixels_tbl[rotation][offset + index];
            offset += cnt;
        }
    }

    // `x` asks for every frame number an id can hold, whatever the picture has.
    for (int frame = 0; frame < (argv[1][1] == 'x' ? ART_ID_MAX_FRAME : hdr->num_frames); frame++) {
        tig_art_id_t id = art_id | (tig_art_id_t)frame << ART_ID_FRAME_SHIFT;
        assert(tig_art_frame_data(id, &data) == TIG_OK);
        int expected = frame < hdr->num_frames ? frame : 0;
        assert(data.width == hdr->frames_tbl[0][expected].width);
        TigVideoBuffer* vb;
        assert(art_get_video_buffer(0, id, &vb) == TIG_OK);
        assert(vb->width > 0);
        if (!roof) assert(vb->width == data.width);
    }
    if (roof) {
        // Pieces 9 to 12 are the mirrored first four, unless the file has them.
        for (int piece = 0; piece < 13; piece++) {
            TigVideoBuffer* vb;
            int shown = piece < 9 ? (piece < hdr->num_frames ? piece : 0) : 9 + (piece - 9 < hdr->num_frames ? piece - 9 : 0);
            int frame = shown < hdr->num_frames ? shown : shown - 9;
            assert(art_get_video_buffer(0, tig_art_roof_id_piece_set(art_id, piece), &vb) == TIG_OK);
            assert(vb->width == hdr->frames_tbl[0][frame].width);
        }
    }

    printf("%d %lu", hdr->num_frames, sum);
    fflush(stdout);
    _exit(0);
}
"""

ARCHIVE = COMMON + r"""
#include <zlib.h>
#define SDL_strcmp strcmp
#define SDL_FOURCC(A, B, C, D) ((A) | ((B) << 8) | ((C) << 16) | ((D) << 24))
#define compat_fopen fopen
typedef struct { uint8_t data[16]; } TigGuid;
typedef struct { int type; } SDL_PathInfo;
static bool SDL_GetPathInfo(const char* path, SDL_PathInfo* info) { (void)path; (void)info; return false; }
static void SDL_strlwr(char* p) { for (; *p; ++p) *p = (char)tolower((unsigned char)*p); }
static void compat_windows_path_to_native(char* p) { for (; *p; ++p) if (*p == '\\') *p = '/'; }
static int fpattern_isvalid(const char* p) { (void)p; return 0; }
static int fpattern_matchn(const char* p, const char* s) { (void)p; (void)s; return 0; }
""" + database_header[database_header.index("typedef struct TigDatabase "):database_header.index(
    "#ifdef __cplusplus", database_header.index("int tig_database_ferror"))] + database[database.index("#define FOURCC_DAT"):] + r"""
int main(int argc, char** argv)
{
    alarm(20);
    if (argc != 2) return 2;
    TigDatabase* db = tig_database_open(argv[1]);
    if (db == NULL) return 1;
    for (unsigned int index = 0; index < db->entries_count; index++) {
        TigDatabaseEntry* entry = &db->entries[index];
        TigDatabaseFileHandle* stream = tig_database_fopen(db, entry->path, "rb");
        if (stream == NULL) return 1;
        char* data = calloc(entry->size + 1, 1);
        size_t size = tig_database_fread(data, 1, entry->size, stream);
        printf("%s=%zu:%.*s;", entry->path, size, size < 100 ? (int)size : 4, size < 100 ? data : "long");
        if (size != entry->size) printf("error=%d;", tig_database_ferror(stream) != 0);
        // Seeking back must decompress again.
        if (size == entry->size && size > 1) {
            assert(tig_database_fseek(stream, 1, SEEK_SET) == 0);
            assert(tig_database_fgetc(stream) == (unsigned char)data[1]);
        }
        free(data);
        tig_database_fclose(stream);
    }
    assert(tig_database_close(db));
    return 0;
}
"""


def picture(frames, count=None, rotations=8, palettes=(1, 0, 0, 0), flags=0, bpp=8, tail=b""):
    """frames: (width, height, stored bytes or None for plain pixels)"""
    data = struct.pack("<3i4i2i", flags, 15, bpp, *palettes, 0, len(frames) if count is None else count) + bytes(96)
    data += b"".join(struct.pack("<256I", *range(256)) for palette in palettes if palette)
    plain = lambda w, h: bytes(1 + i % 250 for i in range(w * h))
    table = b"".join(struct.pack("<7i", w, h, w * h if d is None else len(d), 0, 0, 0, 0) for w, h, d in frames)
    pixels = b"".join(plain(w, h) if d is None else d for w, h, d in frames)
    return data + table * rotations + pixels * rotations + tail


def rle(pixels, chunk=50):
    out = b""
    for at in range(0, len(pixels), chunk):
        part = pixels[at:at + chunk]
        out += bytes([len(part), part[0]]) if len(set(part)) == 1 else bytes([0x80 | len(part)]) + part
    return out


def archive(entries, magic=b" TAD", count=None, names_size=None, cut=None):
    """entries: (name bytes, flags, size, stored bytes)"""
    data, table = b"", b""
    for name, flags, size, stored in entries:
        table += struct.pack("<I", len(name)) + name + struct.pack("<5I", 0, flags, size & 0xFFFFFFFF, len(stored), len(data))
        data += stored
    table = struct.pack("<I", len(entries) if count is None else count) + table
    if cut is not None:
        table = table[:cut]
    guid = b"\1" * 16 if magic == b"1TAD" else b""
    names = sum(len(e[0]) for e in entries) if names_size is None else names_size
    footer = guid + magic + struct.pack("<I", names)
    # The last number is the distance from the end of the file to the table.
    return data + struct.pack("<I", len(data) + 4) + table + footer + struct.pack("<I", 4 + len(table) + len(footer) + 0)


with tempfile.TemporaryDirectory(prefix="arcanum-picture-archives-") as temporary:
    temp = Path(temporary)
    for name, code, libraries in (("picture", PICTURE, []), ("archive", ARCHIVE, ["-lz"])):
        (temp / f"{name}.c").write_text(code)
        subprocess.run([*shlex.split(os.environ.get("CC", "cc")), "-std=gnu17", "-w", str(temp / f"{name}.c"), "-o",
                        str(temp / name), *libraries], check=True)
    failures = []

    def load(program, data, *arguments):
        (temp / "file").write_bytes(data)
        result = subprocess.run([temp / program, *arguments, temp / "file"], capture_output=True, encoding="latin-1")
        return result.returncode, result.stdout

    def check(name, result, expected):
        if result != expected:
            failures.append(f"{name} {result}")

    pixels = bytes(1 + i % 250 for i in range(30 * 20))
    flat = bytes([7]) * 400
    for name, frames, kind in (
        ("plain", [(4, 4, None)], "p"), ("sizes", [(4, 4, None), (9, 3, None), (1, 1, None)], "p"),
        ("roof", [(4 + i, 4, None) for i in range(9)], "r"), ("complete roof", [(4 + i, 4, None) for i in range(13)], "r"),
        ("frame after the last one", [(4, 4, None), (9, 3, None)], "px"),
        ("replacement roof", [(4, 4, None)], "rx"), ("long roof", [(4 + i, 4, None) for i in range(20)], "rx"),
    ):
        code, out = load("picture", picture(frames), kind)
        check(name, (code, out.split(" ")[0]), (0, str(len(frames))))
    plain = load("picture", picture([(30, 20, None), (20, 20, flat)]), "p")
    check("packed pixels", load("picture", picture([(30, 20, rle(pixels)), (20, 20, rle(flat))]), "p"), plain)
    check("one rotation", load("picture", picture([(4, 4, None)], rotations=1, flags=1), "p")[0], 0)

    refused = (1, "")
    for name, data in {
        "run after the pixels": picture([(4, 4, b"\x7f\x41" * 40)]),
        "copy after the pixels": picture([(4, 4, b"\xff" + bytes(127))]),
        "run one pixel too long": picture([(4, 4, b"\x11\x41")]),
        "negative width": picture([(-4, 4, b"\x01\x01")]),
        "negative size": picture([(-4, -4, b"\x01\x01" * 4)]),
        "size overflow": picture([(65536, 65536, b"\x01\x01")]),
        "sum overflow": picture([(40000, 40000, b"\x01\x01")] * 3),
        "no frames": picture([], 0),
        "negative frames": picture([(4, 4, None)], -1),
        "too many frames": picture([(4, 4, None)], 0x10000000),
        "no palette": picture([(4, 4, None)], palettes=(0, 0, 0, 0)),
        "cut": picture([(4, 4, None)])[:-3],
    }.items():
        check(name, load("picture", data, "p"), refused)

    text = b"{1}{Hello}"
    big = b"0123456789" * 5000
    entries = [(b"Art\\Big.dat\0", 2, len(big), zlib.compress(big)), (b"mes\\a.mes\0", 1, len(text), text),
               (b"mes\\b.mes\0", 2, len(text), zlib.compress(text))]
    good = "art/big.dat=50000:long;mes/a.mes=10:{1}{Hello};mes/b.mes=10:{1}{Hello};"
    check("archive", load("archive", archive(entries)), (0, good))
    check("archive with guid", load("archive", archive(entries, b"1TAD")), (0, good))
    check("wrong name table size", load("archive", archive(entries, names_size=8)), (0, good))
    packed = zlib.compress(text)
    for name, data in {
        "too many entries": archive(entries, count=0x7FFFFFFF),
        "one entry too many": archive(entries, count=4),
        "cut table": archive(entries, cut=40),
        "long name": archive([(b"a" * 400 + b"\0", 1, len(text), text)]),
        "name without end": archive([(b"mes", 1, len(text), text)]),
        "negative size": archive([(b"mes\0", 1, -5, text)]),
    }.items():
        check(name, load("archive", data), refused)
    for name, stored in {"short data": packed, "data after the end": packed + bytes(50), "damaged data": packed[:4] + b"\xff" * 30}.items():
        check(name, load("archive", archive([(b"a\0", 2, 200, stored)])), (0, "a=0:;error=1;"))

if failures:
    sys.exit("FAILED: " + "; ".join(failures))
print("Pictures and DAT archives: valid files, frame limits, damaged pictures and damaged archives passed")
