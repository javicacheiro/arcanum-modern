#ifndef ARCANUM_GAME_MODERN_COMBAT_END_H_
#define ARCANUM_GAME_MODERN_COMBAT_END_H_

#include <stdbool.h>
#include <stdint.h>

void modern_combat_end_reset(void);
void modern_combat_end_manual(bool entered);
void modern_combat_end_engaged(int64_t source, int64_t target);
void modern_combat_end_tick(void);

#endif
