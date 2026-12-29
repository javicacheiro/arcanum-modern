#include "game/modern_weapon_choice.h"

#include "game/combat.h"
#include "game/critter.h"
#include "game/gamelib.h"
#include "game/item.h"
#include "game/location.h"
#include "game/modern_weapons.h"
#include "game/obj.h"
#include "game/obj_pool.h"
#include "game/object.h"
#include "game/path.h"
#include "game/player.h"
#include "game/skill.h"
#include "ui/follower_ui.h"

#define CHOICE_FILE "Save\\Current\\renaissance-weapons.dat"
#define CHOICE_MAGIC 0x50575241u /* ARWP */

enum { CHOICE_LIMIT = 128, KIND_MELEE = 0, KIND_RANGED, KIND_COUNT };

typedef struct WeaponChoice {
    ObjectID owner;
    ObjectID weapons[KIND_COUNT];
    int32_t latest;
} WeaponChoice;

static WeaponChoice choices[CHOICE_LIMIT];
static int choice_count;

/* The weapons in hand before one player input. */
static struct { int64_t critter, weapon; } hands[2];
static int input_depth;
/* A weapon dragged out of the inventory window has no owner until it lands. */
static int64_t carried_owner, carried_weapon;
/* The item on the cursor, and whether the player took it from the bag. The AI
 * may ready it meanwhile, so finding it in the hand then says nothing. */
static int64_t cursor_item;
static bool cursor_from_bag;

static struct { int64_t critter, target; Uint64 until; bool blocked; } path_checks[8];
static int path_check_next;

/* When each companion last broke off an attack to swap weapons. */
static struct { int64_t critter; Uint64 until; } swaps[8];
static int swap_next;

static void input_reset(void)
{
    SDL_zeroa(hands);
    input_depth = 0;
    carried_owner = carried_weapon = cursor_item = OBJ_HANDLE_NULL;
    cursor_from_bag = false;
}

void modern_weapon_choice_reset(void)
{
    choice_count = 0;
    SDL_zeroa(path_checks);
    SDL_zeroa(swaps);
    input_reset();
}

static bool eligible(int64_t critter)
{
    return critter != OBJ_HANDLE_NULL && !tig_net_is_active() && obj_handle_is_valid(critter)
        && obj_field_int32_get(critter, OBJ_F_TYPE) == OBJ_TYPE_NPC
        && (obj_field_int32_get(critter, OBJ_F_SPELL_FLAGS) & (OSF_SUMMONED | OSF_FAMILIAR | OSF_MIND_CONTROLLED)) == 0
        && (obj_field_int32_get(critter, OBJ_F_CRITTER_FLAGS) & OCF_ANIMAL) == 0
        && player_is_local_pc_obj(critter_pc_leader_get(critter));
}

static WeaponChoice* find_choice(int64_t critter)
{
    if (choice_count == 0 || !eligible(critter)) return NULL;
    ObjectID owner = obj_get_id(critter);
    for (int i = 0; i < choice_count; i++) {
        if (objid_is_equal(owner, choices[i].owner)) return &choices[i];
    }
    return NULL;
}

/* Whoever has the item in a bag or in hand. Nobody while it is being dragged out. */
static int64_t carrier(int64_t item)
{
    int64_t owner;
    return item != OBJ_HANDLE_NULL && item_parent(item, &owner) && item_inventory_location_get(item) != -1
        ? owner : OBJ_HANDLE_NULL;
}

static int64_t chosen_weapon(const WeaponChoice* choice, int64_t critter, int kind)
{
    if (choice->weapons[kind].type == OID_TYPE_NULL) return OBJ_HANDLE_NULL;
    int64_t weapon = obj_pool_perm_lookup(choice->weapons[kind]);
    return carrier(weapon) == critter ? weapon : OBJ_HANDLE_NULL;
}

bool modern_weapon_is_ranged(int64_t weapon)
{
    return item_weapon_skill(weapon) != SKILL_MELEE || obj_field_int32_get(weapon, OBJ_F_WEAPON_RANGE) >= 3;
}

/* A shield is the one obstacle the companion can put away by itself. */
static bool shield_in_the_way(int64_t critter, int64_t weapon)
{
    return sub_464D20(weapon, ITEM_INV_LOC_WEAPON, critter) == ITEM_CANNOT_NO_FREE_HAND;
}

static bool usable(int64_t critter, int64_t weapon)
{
    if (weapon == OBJ_HANDLE_NULL || !modern_weapon_usable(critter, weapon)) return false;
    int ammo = item_weapon_ammo_type(weapon);
    if (ammo != 10000 && !modern_npc_intrinsic_ammo(critter, weapon)
        && obj_field_int32_get(weapon, OBJ_F_WEAPON_AMMO_CONSUMPTION) > item_ammo_quantity_get(critter, ammo)) return false;
    if (!shield_in_the_way(critter, weapon)) return sub_464D20(weapon, ITEM_INV_LOC_WEAPON, critter) == ITEM_CANNOT_OK;
    int64_t shield = item_wield_get(critter, ITEM_INV_LOC_SHIELD);
    return (obj_field_int32_get(critter, OBJ_F_CRITTER_FLAGS) & (OCF_CRIPPLED_ARMS_ONE | OCF_CRIPPLED_ARMS_BOTH)) == 0
        && item_check_remove(shield) == ITEM_CANNOT_OK
        && item_check_insert(shield, critter, NULL) == ITEM_CANNOT_OK;
}

static bool carries_ranged(int64_t critter, int64_t distance)
{
    int count = obj_field_int32_get(critter, OBJ_F_CRITTER_INVENTORY_NUM);
    for (int i = 0; i < count; i++) {
        int64_t item = obj_arrayfield_handle_get(critter, OBJ_F_CRITTER_INVENTORY_LIST_IDX, i);
        if (item != OBJ_HANDLE_NULL && obj_field_int32_get(item, OBJ_F_TYPE) == OBJ_TYPE_WEAPON
            && modern_weapon_is_ranged(item) && !shield_in_the_way(critter, item) && usable(critter, item)
            && item_weapon_range(item, critter) >= distance) return true;
    }
    return false;
}

/* Search outward from the target: enclosed enemies give a quick, certain answer.
 * An unfinished search is not proof, so the companion keeps the chosen weapon.
 * A detour of more than 36 steps counts as blocked: the fight would be over. */
static bool path_blocked(int64_t critter, int64_t target)
{
    Uint64 now = SDL_GetTicks();
    for (int i = 0; i < (int)SDL_arraysize(path_checks); i++) {
        if (path_checks[i].critter == critter && path_checks[i].target == target && now < path_checks[i].until)
            return path_checks[i].blocked;
    }
    int64_t from = obj_field_int64_get(target, OBJ_F_LOCATION), to = obj_field_int64_get(critter, OBJ_F_LOCATION);
    int64_t goals[8];
    int count = 0;
    for (int direction = 0; direction < 8; direction++) {
        if (location_in_dir(to, direction, &goals[count])) count++;
    }
    int8_t rotations[36];
    PathFlags flags = 0;
    if (!critter_can_open_portals(critter)) flags |= PATH_FLAG_0x0002;
    if (!critter_can_jump_window(critter)) flags |= PATH_FLAG_0x0004;
    PathCreateInfo path = { critter, from, to, SDL_arraysize(rotations), rotations, flags, 0 };
    bool blocked = path_make_to_goals_timed(&path, goals, count, 8) <= 0 && path_last_search_exhausted();
    path_checks[path_check_next].critter = critter;
    path_checks[path_check_next].target = target;
    path_checks[path_check_next].until = now + 2000;
    path_checks[path_check_next].blocked = blocked;
    path_check_next = (path_check_next + 1) % SDL_arraysize(path_checks);
    return blocked;
}

static bool player_controls(int64_t critter)
{
    return critter == modern_party_selected()
        || (combat_turn_based_is_active() && combat_player_controls(critter));
}

ModernWeaponOrder modern_weapon_choice(int64_t critter, int64_t target, int64_t* weapon)
{
    WeaponChoice* choice = find_choice(critter);
    if (choice == NULL) return MODERN_WEAPON_AUTOMATIC;
    int64_t melee = chosen_weapon(choice, critter, KIND_MELEE);
    int64_t ranged = chosen_weapon(choice, critter, KIND_RANGED);
    if (!usable(critter, melee)) melee = OBJ_HANDLE_NULL;
    if (!usable(critter, ranged)) ranged = OBJ_HANDLE_NULL;
    *weapon = melee != OBJ_HANDLE_NULL && ranged != OBJ_HANDLE_NULL
        ? (choice->latest == KIND_RANGED ? ranged : melee)
        : melee != OBJ_HANDLE_NULL ? melee : ranged;
    if (*weapon == OBJ_HANDLE_NULL) return MODERN_WEAPON_AUTOMATIC;

    int64_t held = item_wield_get(critter, ITEM_INV_LOC_WEAPON);
    if (player_controls(critter) || target == OBJ_HANDLE_NULL || !obj_handle_is_valid(target)) {
        /* Nobody to judge the distance to, or the player decides: no swap. */
        if (held != OBJ_HANDLE_NULL && (held == melee || held == ranged)) *weapon = held;
        return MODERN_WEAPON_KEEP;
    }
    if (melee == OBJ_HANDLE_NULL) return MODERN_WEAPON_KEEP;

    int64_t distance = object_dist(critter, target);
    int64_t reach = SDL_max(1, item_weapon_range(melee, critter));
    if (ranged != OBJ_HANDLE_NULL) {
        /* Do not swap back and forth while an enemy steps in and out of reach. */
        bool near = distance <= (held == melee ? reach + 3 : reach);
        *weapon = near && (distance <= reach || !path_blocked(critter, target)) ? melee : ranged;
        return MODERN_WEAPON_KEEP;
    }
    return distance > reach && carries_ranged(critter, distance) && path_blocked(critter, target)
        ? MODERN_WEAPON_ANY_RANGED : MODERN_WEAPON_KEEP;
}

bool modern_weapon_choice_wield(int64_t critter, int64_t weapon)
{
    if (item_wield_get(critter, ITEM_INV_LOC_WEAPON) == weapon) return true;
    if (shield_in_the_way(critter, weapon) && !sub_464C50(critter, ITEM_INV_LOC_SHIELD)) return false;
    return item_wield_set(weapon, ITEM_INV_LOC_WEAPON);
}

bool modern_weapon_choice_pending(int64_t critter, int64_t target)
{
    int64_t weapon;
    if (choice_count == 0 || player_controls(critter)) return false;
    ModernWeaponOrder order = modern_weapon_choice(critter, target, &weapon);
    if (order == MODERN_WEAPON_AUTOMATIC) return false;
    int64_t held = item_wield_get(critter, ITEM_INV_LOC_WEAPON);
    if (held != OBJ_HANDLE_NULL && item_check_remove(held) != ITEM_CANNOT_OK) return false;
    if (order == MODERN_WEAPON_KEEP) return held != weapon;
    return held == OBJ_HANDLE_NULL || !modern_weapon_is_ranged(held) || !usable(critter, held)
        || item_weapon_range(held, critter) < object_dist(critter, target);
}

bool modern_weapon_choice_interrupts(int64_t critter, int64_t target)
{
    /* Expert AI plans its own swaps between attacks. */
    if (choice_count == 0 || !combat_realtime_active() || settings_get_value(&settings, MODERN_ALLY_AI_KEY) == 1
        || !modern_weapon_choice_pending(critter, target)) return false;
    Uint64 now = SDL_GetTicks();
    for (int i = 0; i < (int)SDL_arraysize(swaps); i++) {
        if (swaps[i].critter == critter && now < swaps[i].until) return false;
    }
    swaps[swap_next].critter = critter;
    swaps[swap_next].until = now + 2000;
    swap_next = (swap_next + 1) % SDL_arraysize(swaps);
    return true;
}

bool modern_weapon_choice_any(int64_t critter)
{
    return find_choice(critter) != NULL;
}

bool modern_weapon_choice_usable(int64_t critter, int64_t weapon)
{
    WeaponChoice* choice = find_choice(critter);
    return choice != NULL && weapon != OBJ_HANDLE_NULL
        && (weapon == chosen_weapon(choice, critter, KIND_MELEE) || weapon == chosen_weapon(choice, critter, KIND_RANGED))
        && usable(critter, weapon);
}

bool modern_weapon_choice_allows(int64_t critter, int64_t weapon, int64_t target)
{
    int64_t chosen;
    ModernWeaponOrder order = modern_weapon_choice(critter, target, &chosen);
    if (order == MODERN_WEAPON_AUTOMATIC || modern_weapon_choice_usable(critter, weapon)) return true;
    return order == MODERN_WEAPON_ANY_RANGED && weapon != OBJ_HANDLE_NULL && modern_weapon_is_ranged(weapon);
}

static void remove_empty(WeaponChoice* choice)
{
    if (choice->weapons[KIND_MELEE].type == OID_TYPE_NULL && choice->weapons[KIND_RANGED].type == OID_TYPE_NULL)
        *choice = choices[--choice_count];
}

static void forget(int64_t critter, int64_t weapon)
{
    WeaponChoice* choice = find_choice(critter);
    if (choice == NULL) return;
    for (int kind = 0; kind < KIND_COUNT; kind++) {
        if (chosen_weapon(choice, critter, kind) == weapon) choice->weapons[kind] = (ObjectID){ .type = OID_TYPE_NULL };
    }
    remove_empty(choice);
}

static void remember(int64_t critter, int64_t weapon)
{
    WeaponChoice* choice = find_choice(critter);
    if (choice == NULL) {
        /* A full table makes room by dropping someone who is not in the party. */
        for (int i = 0; choice_count == CHOICE_LIMIT && i < choice_count; i++) {
            if (!eligible(obj_pool_perm_lookup(choices[i].owner))) choices[i] = choices[--choice_count];
        }
        if (choice_count == CHOICE_LIMIT) return;
        choice = &choices[choice_count++];
        SDL_zerop(choice);
        choice->owner = obj_get_id(critter);
    }
    int kind = modern_weapon_is_ranged(weapon) ? KIND_RANGED : KIND_MELEE;
    choice->weapons[kind] = obj_get_id(weapon);
    choice->latest = kind;
}

void modern_weapon_choice_input_begin(int64_t critter, int64_t other)
{
    if (input_depth++ > 0) return;
    int64_t members[] = { critter, other != critter ? other : OBJ_HANDLE_NULL };
    for (int i = 0; i < 2; i++) {
        hands[i].critter = eligible(members[i]) ? members[i] : OBJ_HANDLE_NULL;
        hands[i].weapon = hands[i].critter ? item_wield_get(hands[i].critter, ITEM_INV_LOC_WEAPON) : OBJ_HANDLE_NULL;
    }
}

void modern_weapon_choice_input_end(int64_t dragged)
{
    if (input_depth == 0 || --input_depth > 0) return;
    bool from_bag = false;
    for (int i = 0; i < 2; i++) {
        int64_t critter = hands[i].critter, before = hands[i].weapon;
        if (critter == OBJ_HANDLE_NULL || !eligible(critter)) continue;
        int64_t held = item_wield_get(critter, ITEM_INV_LOC_WEAPON);
        if (dragged != OBJ_HANDLE_NULL && dragged != cursor_item && carrier(dragged) == critter
            && (dragged != before || (held != OBJ_HANDLE_NULL && held != before))) from_bag = true;
        bool readied_by_ai = cursor_from_bag && before == cursor_item && before != OBJ_HANDLE_NULL;
        if (held == before) {
            /* Dropped on the hand, where the AI had already put it. */
            if (readied_by_ai && dragged == OBJ_HANDLE_NULL) remember(critter, held);
            continue;
        }
        if (held != OBJ_HANDLE_NULL) {
            /* Putting back a weapon after a cancelled drag is not a new choice. */
            if (critter != carried_owner || held != carried_weapon) remember(critter, held);
        } else if (obj_handle_is_valid(before)) {
            if (carrier(before) == critter) {
                if (!readied_by_ai) forget(critter, before);
            } else if (carrier(before) == OBJ_HANDLE_NULL) {
                carried_owner = critter;
                carried_weapon = before;
            }
        }
    }
    if (dragged != cursor_item) {
        cursor_item = dragged;
        cursor_from_bag = from_bag;
    }
    if (carried_weapon == OBJ_HANDLE_NULL) return;
    if (!obj_handle_is_valid(carried_weapon) || !obj_handle_is_valid(carried_owner)) {
        carried_owner = carried_weapon = OBJ_HANDLE_NULL;
    } else if (carrier(carried_weapon) != OBJ_HANDLE_NULL) {
        if (carrier(carried_weapon) == carried_owner
            && item_wield_get(carried_owner, ITEM_INV_LOC_WEAPON) != carried_weapon) forget(carried_owner, carried_weapon);
        carried_owner = carried_weapon = OBJ_HANDLE_NULL;
    }
}

bool modern_weapon_choice_marked(int64_t weapon)
{
    int64_t owner = choice_count ? carrier(weapon) : OBJ_HANDLE_NULL;
    WeaponChoice* choice = find_choice(owner);
    return choice != NULL && (weapon == chosen_weapon(choice, owner, KIND_MELEE)
        || weapon == chosen_weapon(choice, owner, KIND_RANGED));
}

void modern_weapon_choice_clear(int64_t weapon)
{
    if (!modern_weapon_choice_marked(weapon)) return;
    int64_t owner = carrier(weapon);
    forget(owner, weapon);
    /* Let the companion look at its equipment again. */
    obj_field_int32_set(owner, OBJ_F_NPC_FLAGS, obj_field_int32_get(owner, OBJ_F_NPC_FLAGS) | ONF_CHECK_WIELD);
}

/* The item now belongs to someone else, or lies on the ground (no parent). */
void modern_weapon_choice_moved(int64_t item, int64_t parent)
{
    if (choice_count == 0 || obj_field_int32_get(item, OBJ_F_TYPE) != OBJ_TYPE_WEAPON) return;
    for (int i = choice_count - 1; i >= 0; i--) {
        if (parent != OBJ_HANDLE_NULL && obj_pool_perm_lookup(choices[i].owner) == parent) continue;
        for (int kind = 0; kind < KIND_COUNT; kind++) {
            if (choices[i].weapons[kind].type != OID_TYPE_NULL && obj_pool_perm_lookup(choices[i].weapons[kind]) == item)
                choices[i].weapons[kind] = (ObjectID){ .type = OID_TYPE_NULL };
        }
        remove_empty(&choices[i]);
    }
}

/* Destroyed weapons leave no trace in the inventory of a companion nearby.
 * Companions left on another map keep theirs until they can be checked. */
static void prune(void)
{
    for (int i = choice_count - 1; i >= 0; i--) {
        if (obj_pool_perm_lookup(choices[i].owner) == OBJ_HANDLE_NULL) continue;
        for (int kind = 0; kind < KIND_COUNT; kind++) {
            if (obj_pool_perm_lookup(choices[i].weapons[kind]) == OBJ_HANDLE_NULL)
                choices[i].weapons[kind] = (ObjectID){ .type = OID_TYPE_NULL };
        }
        remove_empty(&choices[i]);
    }
}

/* Optional member of the save archive. Older versions ignore it, and a party
 * without choices does not have one. */
bool modern_weapon_choice_save(void)
{
    prune();
    if (choice_count == 0) {
        return !tig_file_exists(CHOICE_FILE, NULL) || tig_file_remove(CHOICE_FILE) == 0;
    }
    TigFile* file = tig_file_fopen(CHOICE_FILE, "wb");
    if (file == NULL) return false;
    uint32_t header[] = { CHOICE_MAGIC, 1, (uint32_t)choice_count };
    bool ok = tig_file_fwrite(header, sizeof(header), 1, file) == 1;
    for (int i = 0; ok && i < choice_count; i++) {
        ok = tig_file_fwrite(&choices[i].owner, sizeof(ObjectID), 1, file) == 1
            && tig_file_fwrite(choices[i].weapons, sizeof(ObjectID), KIND_COUNT, file) == KIND_COUNT
            && tig_file_fwrite(&choices[i].latest, sizeof(int32_t), 1, file) == 1;
    }
    return tig_file_fclose(file) == 0 && ok;
}

/* Losing a preference is better than refusing a save: a damaged file is
 * reported in the save journal and the companions choose for themselves. */
void modern_weapon_choice_load(void)
{
    modern_weapon_choice_reset();
    TigFile* file = tig_file_fopen(CHOICE_FILE, "rb");
    if (file == NULL) return;
    uint32_t header[3];
    bool ok = tig_file_fread(header, sizeof(header), 1, file) == 1
        && header[0] == CHOICE_MAGIC && header[1] == 1 && header[2] <= CHOICE_LIMIT;
    int count = ok ? (int)header[2] : 0;
    for (int i = 0; ok && i < count; i++) {
        WeaponChoice* choice = &choices[i];
        ok = tig_file_fread(&choice->owner, sizeof(ObjectID), 1, file) == 1
            && tig_file_fread(choice->weapons, sizeof(ObjectID), KIND_COUNT, file) == KIND_COUNT
            && tig_file_fread(&choice->latest, sizeof(int32_t), 1, file) == 1
            && choice->owner.type != OID_TYPE_NULL && objid_is_valid(choice->owner)
            && objid_is_valid(choice->weapons[KIND_MELEE]) && objid_is_valid(choice->weapons[KIND_RANGED])
            && (choice->latest == KIND_MELEE || choice->latest == KIND_RANGED);
        for (int j = 0; ok && j < i; j++) ok = !objid_is_equal(choice->owner, choices[j].owner);
    }
    ok = ok && tig_file_ftell(file) == tig_file_filelength(file);
    tig_file_fclose(file);
    if (ok) choice_count = count;
    else gamelib_save_log("load_ignored", "renaissance-weapons.dat");
}
