"""A file copied from an archive is complete whatever its size, also an exact multiple of the buffer."""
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


code = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#define N (6 * 32768)
typedef struct { unsigned char data[N]; unsigned int size, position; bool broken; } TigFile;
static int tig_file_filelength(TigFile* file) { return (int)file->size; }
/* As in the game: reading or writing nothing does not count as one item. */
static size_t tig_file_fread(void* buffer, size_t size, size_t count, TigFile* file)
{
    if (size == 0 || file->broken || file->position + size * count > file->size) return 0;
    memcpy(buffer, file->data + file->position, size * count);
    file->position += (unsigned int)(size * count);
    return count;
}
static size_t tig_file_fwrite(const void* buffer, size_t size, size_t count, TigFile* file)
{
    if (size == 0 || file->broken) return 0;
    assert(file->size + size * count <= N);
    memcpy(file->data + file->size, buffer, size * count);
    file->size += (unsigned int)(size * count);
    return count;
}
''' + function('first_party/tig/src/file.c', 'bool tig_file_copy_internal(TigFile* dst, TigFile* src)') + r'''
static TigFile in, out;
static bool copy(unsigned int size, bool no_read, bool no_write)
{
    memset(&out, 0, sizeof(out));
    for (unsigned int i = 0; i < N; i++) in.data[i] = (unsigned char)(i * 7 + i / 251);
    in.size = size; in.position = 0; in.broken = no_read; out.broken = no_write;
    return tig_file_copy_internal(&out, &in);
}
int main(void)
{
    /* 163840 is the size of four voice lines of the game. */
    const unsigned int sizes[] = { 0, 1, 32767, 32768, 32769, 65536, 100000, 163840, 163841 };
    for (size_t i = 0; i < sizeof(sizes) / sizeof(sizes[0]); i++) {
        assert(copy(sizes[i], false, false));
        assert(out.size == sizes[i] && memcmp(in.data, out.data, sizes[i]) == 0);
        if (sizes[i] != 0) assert(!copy(sizes[i], true, false) && !copy(sizes[i], false, true));
    }
    puts("PASS: copies of every size are complete, and failed reads and writes are reported");
}
'''
with tempfile.TemporaryDirectory(prefix='renaissance-whole-block-copies-') as temporary:
    source, program = Path(temporary) / 'test.c', Path(temporary) / 'test'
    source.write_text(code, encoding='utf-8')
    subprocess.run([*shlex.split(os.environ.get('CC', 'cc')), '-std=c11', '-Wall', '-Wextra', '-Werror',
                    '-Wno-unused-parameter', str(source), '-o', str(program)], check=True)
    subprocess.run([str(program)], check=True)
