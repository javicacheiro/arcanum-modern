#ifndef ARCANUM_GAME_MODERN_WEAPON_CHOICE_H_
#define ARCANUM_GAME_MODERN_WEAPON_CHOICE_H_

#include <stdbool.h>
#include <stdint.h>

/* Weapons the player put in a companion's hand: one for close combat and one
 * for long range. Without a choice the engine's own selection is unchanged. */
typedef enum ModernWeaponOrder {
    MODERN_WEAPON_AUTOMATIC,
    MODERN_WEAPON_KEEP,
    /* The chosen melee weapon cannot get to the target: any gun, bow or throw. */
    MODERN_WEAPON_ANY_RANGED,
} ModernWeaponOrder;

ModernWeaponOrder modern_weapon_choice(int64_t critter, int64_t target, int64_t* weapon);
bool modern_weapon_choice_wield(int64_t critter, int64_t weapon);
bool modern_weapon_choice_pending(int64_t critter, int64_t target);
bool modern_weapon_is_ranged(int64_t weapon);

/* A real-time attack repeats without another look at the equipment. True when it
 * should stop for a swap, at most once every two seconds: if the swap then
 * fails, the companion goes on fighting with the weapon in hand. */
bool modern_weapon_choice_interrupts(int64_t critter, int64_t target);

/* Expert AI: which weapons it may plan with, and which it may ready. */
bool modern_weapon_choice_any(int64_t critter);
bool modern_weapon_choice_allows(int64_t critter, int64_t weapon, int64_t target);
bool modern_weapon_choice_usable(int64_t critter, int64_t weapon);

/* Bracket player equipment input. A new weapon in hand becomes a choice; one
 * taken off by hand is forgotten. Equipment changed elsewhere never counts.
 * Dragged is the item left on the cursor, if any. */
void modern_weapon_choice_input_begin(int64_t critter, int64_t other);
void modern_weapon_choice_input_end(int64_t dragged);

bool modern_weapon_choice_marked(int64_t weapon);
void modern_weapon_choice_clear(int64_t weapon);
void modern_weapon_choice_moved(int64_t item, int64_t parent);

void modern_weapon_choice_reset(void);
bool modern_weapon_choice_save(void);
void modern_weapon_choice_load(void);

#endif
