#include "game/modern_combat_end.h"

#include <tig/tig.h>

#include "game/ai.h"
#include "game/anim.h"
#include "game/anim_private.h"
#include "game/combat.h"
#include "game/critter.h"
#include "game/gamelib.h"
#include "game/obj.h"
#include "game/obj_pool.h"
#include "game/object.h"
#include "game/player.h"

#include "ui/intgame.h"

#define COMBAT_END_CHECK 250
#define COMBAT_END_DELAY 1000
#define COMBAT_END_ACTORS 128

/* A fight that drew the party into combat mode also takes it out again.
 * Combat mode chosen by the player stays until they leave it, and so does
 * one without any opponent, such as breaking down a door. With the option off,
 * the fight is still followed so that turning it on later can end it. */
static bool end_manual;
static bool end_fought;
static bool end_settled;
static tig_timestamp_t end_settled_at;
static tig_timestamp_t end_checked_at;

void modern_combat_end_reset(void)
{
    end_manual = false;
    end_fought = false;
    end_settled = false;
}

void modern_combat_end_manual(bool entered)
{
    modern_combat_end_reset();
    end_manual = entered;
}

static bool combat_end_critter(int64_t obj)
{
    return obj != OBJ_HANDLE_NULL && obj_handle_is_valid(obj)
        && obj_type_is_critter(obj_field_int32_get(obj, OBJ_F_TYPE));
}

static bool combat_end_party(int64_t obj)
{
    return player_is_local_pc_obj(obj) || player_is_local_pc_obj(critter_pc_leader_get(obj));
}

/* An opponent killed by the first blow may never be seen as a threat. */
void modern_combat_end_engaged(int64_t source, int64_t target)
{
    if (combat_end_critter(source) && combat_end_critter(target)
        && combat_end_party(source) != combat_end_party(target)) end_fought = true;
}

/* Someone knocked out can get up and fight again, so only death counts. */
static bool combat_end_alive(int64_t obj)
{
    return combat_end_critter(obj) && !critter_is_dead(obj);
}

static bool combat_end_busy(int64_t obj)
{
    AnimID current, fidget;
    return sub_423300(obj, &current)
        && !(anim_is_current_goal_type(obj, AG_ANIM_FIDGET, &fidget) && anim_id_is_equal(&current, &fidget));
}

/* Whether an opponent is still in the fight. In turns, those in the initiative bar
 * count even while helpless or running away. In real time they must be
 * fighting, helpless or able to see the party. */
static bool combat_end_threat(int64_t pc, int64_t obj, bool turns)
{
    if (!combat_end_alive(obj) || combat_end_party(obj)
        || obj_field_int32_get(obj, OBJ_F_TYPE) != OBJ_TYPE_NPC || ai_surrendered(obj, NULL)) return false;
    if (ai_is_fighting(obj)) {
        int64_t focus = obj_field_handle_get(obj, OBJ_F_NPC_COMBAT_FOCUS);
        if (combat_end_critter(focus) && combat_end_party(focus)) return true;
    }
    return ai_shitlist_has(obj, pc) && (turns || !critter_is_active(obj) || ai_can_see(obj, pc) == 0);
}

static bool combat_end_member_fighting(int64_t obj)
{
    if (!critter_is_active(obj)) return false;
    if (anim_is_current_goal_type(obj, AG_ATTEMPT_ATTACK, NULL)) return true;
    return obj_field_int32_get(obj, OBJ_F_TYPE) == OBJ_TYPE_NPC && ai_is_fighting(obj)
        && combat_end_alive(obj_field_handle_get(obj, OBJ_F_NPC_COMBAT_FOCUS));
}

static bool combat_end_opponents(int64_t pc, bool turns, bool unnoticed)
{
    int64_t actors[COMBAT_END_ACTORS];
    int count = 0;
    bool found = false;
    if (turns) {
        count = combat_visibility_actors(actors, COMBAT_END_ACTORS);
    } else {
        ObjectList nearby;
        object_list_vicinity(pc, OBJ_TM_NPC, &nearby);
        for (ObjectNode* node = nearby.head; node != NULL && count < COMBAT_END_ACTORS; node = node->next) {
            actors[count++] = node->obj;
        }
        object_list_destroy(&nearby);
    }
    for (int index = 0; index < count && !found; index++) {
        int64_t obj = actors[index];
        if (!unnoticed) {
            found = combat_end_threat(pc, obj, turns);
        } else {
            /* Someone about to attack on sight would only start it again. */
            found = combat_end_alive(obj) && !combat_end_party(obj)
                && obj_field_int32_get(obj, OBJ_F_TYPE) == OBJ_TYPE_NPC && !ai_surrendered(obj, NULL)
                && ai_can_see(obj, pc) == 0 && ai_check_kos(obj, pc) != AI_KOS_NO;
        }
    }
    return found;
}

static bool combat_end_party_fighting(int64_t pc)
{
    ObjectList followers;
    bool fighting = combat_end_member_fighting(pc);
    object_list_all_followers(pc, &followers);
    for (ObjectNode* node = followers.head; node != NULL && !fighting; node = node->next) {
        fighting = combat_end_member_fighting(node->obj);
    }
    object_list_destroy(&followers);
    return fighting;
}

void modern_combat_end_tick(void)
{
    if (tig_net_is_active() || gamelib_in_reset() || gamelib_in_load() || gamelib_in_save()) return;
    int64_t pc = player_get_local_pc_obj();
    if (pc == OBJ_HANDLE_NULL || !combat_critter_is_combat_mode_active(pc)) {
        modern_combat_end_reset();
        return;
    }
    if (end_manual || !combat_tactical_enabled() || tig_timer_elapsed(end_checked_at) < COMBAT_END_CHECK) return;
    tig_timer_now(&end_checked_at);

    bool turns = combat_turn_based_is_active();
    if (combat_end_opponents(pc, turns, false)) {
        end_fought = true;
        end_settled = false;
        return;
    }
    if (!settings_get_value(&settings, MODERN_COMBAT_END_KEY)
        || !end_fought || !critter_is_active(pc) || intgame_mode_get() != INTGAME_MODE_MAIN
        || (turns && combat_end_busy(combat_turn_based_whos_turn_get()))
        || combat_end_party_fighting(pc) || !combat_can_exit_combat_mode(pc)) {
        end_settled = false;
        return;
    }
    if (!end_settled) {
        end_settled = true;
        tig_timer_now(&end_settled_at);
        return;
    }
    if (tig_timer_elapsed(end_settled_at) < COMBAT_END_DELAY) return;
    end_settled = false;
    if (combat_end_opponents(pc, turns, true)) return;
    combat_log_control(turns ? combat_turn_based_whos_turn_get() : combat_input_actor(), pc, "automatic_exit");
    combat_stop_party_object_attacks(pc);
    combat_critter_deactivate_combat_mode(pc);
}
