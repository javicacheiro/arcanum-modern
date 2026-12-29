/* Whole-map A* for journeys between sectors. The original search only looks
 * eight sectors around an obstacle; this one runs when that fails. */
enum { WORLD_PATH_MAX_SECTORS = 1 << 23, WORLD_PATH_STEP = 10, WORLD_PATH_ENCLOSED = 1 << 16 };

typedef struct WorldPathEntry {
    int estimate, distance, index;
} WorldPathEntry;

typedef struct WorldPathHeap {
    WorldPathEntry* items;
    int count, capacity;
} WorldPathHeap;

static bool world_path_less(WorldPathEntry a, WorldPathEntry b)
{
    return a.estimate < b.estimate || (a.estimate == b.estimate && a.distance < b.distance);
}

static bool world_path_push(WorldPathHeap* heap, WorldPathEntry entry)
{
    if (heap->count == heap->capacity) {
        int capacity = heap->capacity ? heap->capacity * 2 : 4096;
        WorldPathEntry* items = realloc(heap->items, (size_t)capacity * sizeof(*items));
        if (items == NULL) return false;
        heap->items = items;
        heap->capacity = capacity;
    }
    int i = heap->count++;
    while (i > 0 && world_path_less(entry, heap->items[(i - 1) / 2])) {
        heap->items[i] = heap->items[(i - 1) / 2];
        i = (i - 1) / 2;
    }
    heap->items[i] = entry;
    return true;
}

static WorldPathEntry world_path_pop(WorldPathHeap* heap)
{
    WorldPathEntry result = heap->items[0], last = heap->items[--heap->count];
    int i = 0;
    while (i * 2 + 1 < heap->count) {
        int child = i * 2 + 1;
        if (child + 1 < heap->count && world_path_less(heap->items[child + 1], heap->items[child])) child++;
        if (!world_path_less(heap->items[child], last)) break;
        heap->items[i] = heap->items[child];
        i = child;
    }
    heap->items[i] = last;
    return result;
}

static int64_t world_sector_at(int index, int width)
{
    return SECTOR_MAKE((int64_t)(index % width), (int64_t)(index / width));
}

/* Which sectors the terrain closes. It is compressed by rows, with only a
 * few in memory: read it once, in order, and keep it while the map is open. */
static bool* world_sectors;
static int world_sectors_width, world_sectors_height;

void wmap_path_reset(void)
{
    free(world_sectors);
    world_sectors = NULL;
}

static bool world_sectors_load(int width, int height)
{
    if (world_sectors != NULL && world_sectors_width == width && world_sectors_height == height) return true;
    wmap_path_reset();
    world_sectors = malloc((size_t)width * height);
    if (world_sectors == NULL) return false;
    world_sectors_width = width;
    world_sectors_height = height;
    for (int i = 0; i < width * height; i++) world_sectors[i] = terrain_is_blocked(world_sector_at(i, width));

    /* A sector with a file of its own, such as a bridge, is open on blocked terrain. */
    int64_t* files;
    int count = sector_files_get(&files);
    for (int i = 0; i < count; i++) {
        int64_t x = SECTOR_X(files[i]), y = SECTOR_Y(files[i]);
        if (x >= 0 && x < width && y >= 0 && y < height) world_sectors[x + y * width] = false;
    }
    free(files);
    return true;
}

/* Same rule as the original search. Scripts close and open sectors during the
 * game, so that list is always asked. */
static bool world_sector_blocked(int index)
{
    return world_sectors[index] || sector_is_blocked(world_sector_at(index, world_sectors_width));
}

/* The neighbours of a sector inside the map, by rotation; -1 outside. */
static int world_path_neighbour(int index, int rotation, int width, int height)
{
    int64_t next;
    if (!sector_in_dir(world_sector_at(index, width), rotation, &next)) return -1;
    int64_t x = SECTOR_X(next), y = SECTOR_Y(next);
    return x < 0 || y < 0 || x >= width || y >= height ? -1 : (int)(x + y * width);
}

/* Islands and closed valleys are small: look around the destination first,
 * so that an impossible journey does not search the whole continent. */
static bool world_path_enclosed(int target, int start, int width, int height)
{
    int* queue = malloc(WORLD_PATH_ENCLOSED * sizeof(*queue));
    uint8_t* seen = calloc((size_t)width * height, 1);
    bool enclosed = queue != NULL && seen != NULL;
    int head = 0, tail = 0;
    if (enclosed) {
        queue[tail++] = target;
        seen[target] = 1;
    }
    while (enclosed && head < tail) {
        int index = queue[head++];
        for (int rotation = 0; rotation < 8; rotation++) {
            int next = world_path_neighbour(index, rotation, width, height);
            if (next < 0 || seen[next] || (next != start && world_sector_blocked(next))) continue;
            if (next == start || tail == WORLD_PATH_ENCLOSED) {
                enclosed = false;
                break;
            }
            seen[next] = 1;
            queue[tail++] = next;
        }
    }
    free(seen);
    free(queue);
    return enclosed;
}

static int world_path_distance(int a, int b, int width)
{
    int dx = abs(a % width - b % width), dy = abs(a / width - b / width);
    return dx > dy ? dx : dy;
}

static int64_t world_path_distance_between(int64_t a, int64_t b)
{
    int64_t dx = SECTOR_X(a) - SECTOR_X(b), dy = SECTOR_Y(a) - SECTOR_Y(b);
    if (dx < 0) dx = -dx;
    if (dy < 0) dy = -dy;
    return dx > dy ? dx : dy;
}

/* The nearest of some neighbouring sectors, the first of them in the middle.
 * On success, path_info->to is the one that was reached. */
int wmap_path_search(WmapPathInfo* path_info, const int64_t* targets, int count)
{
    int64_t limit_x, limit_y;
    sector_limits_get(&limit_x, &limit_y);
    int64_t from_x = SECTOR_X(path_info->from), from_y = SECTOR_Y(path_info->from);
    if (count <= 0 || limit_x <= 0 || limit_y <= 0 || limit_x > WORLD_PATH_MAX_SECTORS / limit_y
        || from_x < 0 || from_y < 0 || from_x >= limit_x || from_y >= limit_y) {
        return 0;
    }
    int64_t spread = 0;
    for (int i = 0; i < count; i++) {
        int64_t x = SECTOR_X(targets[i]), y = SECTOR_Y(targets[i]), distance = world_path_distance_between(targets[i], targets[0]);
        if (targets[i] == path_info->from || x < 0 || y < 0 || x >= limit_x || y >= limit_y) return 0;
        if (distance > spread) spread = distance;
    }

    int width = (int)limit_x, height = (int)limit_y;
    int start = (int)(from_x + from_y * width);
    int target = (int)(SECTOR_X(targets[0]) + SECTOR_Y(targets[0]) * width);
    if (!world_sectors_load(width, height)) return 0;
    if (count == 1 && (world_sector_blocked(target) || world_path_enclosed(target, start, width, height))) return 0;

    int* costs = calloc((size_t)width * height, sizeof(*costs)); /* Zero is not reached yet. */
    int8_t* rotations = malloc((size_t)width * height);
    WorldPathHeap heap = { 0 };
    int steps = 0;
    if (costs != NULL && rotations != NULL) {
        costs[start] = 1;
        rotations[start] = -1;
        world_path_push(&heap, (WorldPathEntry) { 0, 0, start });
    }
    while (heap.count > 0) {
        WorldPathEntry entry = world_path_pop(&heap);
        int index = entry.index, cost = costs[index];
        /* A cheaper way here was found after this entry. */
        if (index != start && entry.estimate - entry.distance * WORLD_PATH_STEP > cost) continue;
        bool arrived = false;
        for (int i = 0; entry.distance == 0 && !arrived && i < count; i++) arrived = world_sector_at(index, width) == targets[i];
        if (arrived && index != start) {
            path_info->to = world_sector_at(index, width);
            for (int i = index; i != start; steps++) {
                i = world_path_neighbour(i, (rotations[i] + 4) % 8, width, height);
            }
            if (steps > path_info->max_rotations) {
                steps = 0;
                break;
            }
            for (int i = index, step = steps; step > 0;) {
                path_info->rotations[--step] = rotations[i];
                i = world_path_neighbour(i, (rotations[i] + 4) % 8, width, height);
            }
            break;
        }
        for (int rotation = 0; rotation < 8; rotation++) {
            int next = world_path_neighbour(index, rotation, width, height);
            if (next < 0) continue;
            int next_cost = cost + WORLD_PATH_STEP + (rotations[index] >= 0 && rotations[index] != rotation);
            if (costs[next] != 0 && costs[next] <= next_cost) continue;
            if (world_sector_blocked(next)) continue;
            costs[next] = next_cost;
            rotations[next] = (int8_t)rotation;
            int distance = world_path_distance(next, target, width) - (int)spread;
            if (distance < 0) distance = 0;
            WorldPathEntry open = { next_cost + distance * WORLD_PATH_STEP, distance, next };
            if (!world_path_push(&heap, open)) {
                heap.count = 0; /* Out of memory: no route. */
                break;
            }
        }
    }
    free(heap.items);
    free(rotations);
    free(costs);
    return steps;
}
