enum { PARTY_CATCH_UP_CHECK_MS = 100, PARTY_CATCH_UP_DISTANCE = 4 };

/* Companions otherwise notice that their guide has left, or is no longer within
 * a short walk, only at their next heartbeat, up to five seconds later. */
static void party_catch_up(int64_t obj)
{
    int64_t target = modern_party_follow_target(obj, critter_leader_get(obj));
    if (!target || !anim_pace_guide(obj, target) || !critter_is_active(obj)
        || object_dist(obj, target) <= PARTY_CATCH_UP_DISTANCE) return;
    if (obj_field_int32_get(obj, OBJ_F_TYPE) == OBJ_TYPE_NPC
        && (obj_field_int32_get(obj, OBJ_F_NPC_FLAGS) & ONF_AI_WAIT_HERE)) return;
    int anim = tig_art_id_anim_get(obj_field_int32_get(obj, OBJ_F_CURRENT_AID));
    if (anim == TIG_ART_ANIM_STAND || (anim == TIG_ART_ANIM_WALK && critter_fatigue_current(obj) > 0
        && critter_encumbrance_level_get(obj) < ENCUMBRANCE_LEVEL_SIGNIFICANT)) anim_goal_follow_obj(obj, target);
}

void modern_party_catch_up_tick(const int64_t* members, int count)
{
    static Uint64 next_check;
    Uint64 now = SDL_GetTicks();
    if (now < next_check || sub_45B300() || dialog_ui_is_local_pc_in_dialog()) return;
    next_check = now + PARTY_CATCH_UP_CHECK_MS;
    party_catch_up(player_get_local_pc_obj());
    for (int i = 0; i < count; i++) party_catch_up(members[i]);
}
