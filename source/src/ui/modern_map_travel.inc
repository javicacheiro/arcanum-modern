static int64_t town_travel_actor,town_travel_destination;
static int64_t* town_travel_points;
static int town_travel_count,town_travel_next,town_travel_map;
static Uint64 town_travel_idle_since;
/* After an arrival, the traveller whose companions are still on their way. */
static int64_t town_arrived_actor;
static Uint64 town_arrived_until;
enum {TOWN_ARRIVAL_WAIT_MS=10000,TOWN_FOLLOW_CHECK_MS=100,TOWN_FOLLOW_DISTANCE=4,TOWN_CATCH_UP_DISTANCE=7,TOWN_CATCH_UP_LIMIT=3};

void modern_map_route_cancel_tracking(void)
{
    free(town_travel_points);town_travel_points=NULL;
    town_travel_count=town_travel_next=0;
    town_travel_actor=town_arrived_actor=OBJ_HANDLE_NULL;town_travel_idle_since=0;
}

static void town_route_feedback(void)
{
    MesFileEntry entry={.num=610};mes_get_msg(wmap_ui_worldmap_mes_file,&entry);
    UiMessage message={.type=UI_MSG_TYPE_FEEDBACK,.str=entry.str};
    intgame_message_window_display_msg(&message);
}

/* Walking is 1x and running 2x. Faster speeds run with extra movement steps. */
static bool town_route_move(int64_t actor,int64_t to)
{
    int speed=tig_net_is_active()?0:modern_ui_travel_speed();
    if(!speed)return anim_goal_move_to_tile(actor,to);
    if(speed>1 && critter_encumbrance_level_get(actor)<ENCUMBRANCE_LEVEL_SIGNIFICANT)
        return anim_goal_run_to_tile(actor,to);
    return anim_goal_walk_to_tile(actor,to);
}

int64_t modern_map_travel_actor(void) {return town_travel_actor;}

int64_t modern_map_travel_guide(int64_t obj,int64_t followed)
{
    int64_t guide=town_travel_actor?town_travel_actor:town_arrived_actor;
    if(!guide || modern_ui_travel_speed()<2 || tig_net_is_active() || combat_turn_based_is_active())return OBJ_HANDLE_NULL;
    if(!town_travel_actor && (obj==guide || combat_input_actor()!=guide || map_current_map()!=town_travel_map
        || SDL_GetTicks()>=town_arrived_until
        || obj_field_int64_get(guide,OBJ_F_LOCATION)!=town_travel_destination))return OBJ_HANDLE_NULL;
    int64_t pc=player_get_local_pc_obj();
    if(obj!=guide && (!followed || (obj!=pc && critter_pc_leader_get(obj)!=pc)))return OBJ_HANDLE_NULL;
    if(combat_critter_is_combat_mode_active(guide) || combat_critter_is_combat_mode_active(obj))return OBJ_HANDLE_NULL;
    return guide;
}

int modern_map_travel_boost(int64_t obj,int64_t followed)
{
    int64_t guide=modern_map_travel_guide(obj,followed);
    if(!guide)return 1;
    int boost=modern_ui_travel_speed()/2;
    if(obj==guide)return boost;
    /* A companion too loaded to run, or held up on the way, closes the gap: one
     * more share of steps for every few tiles behind. */
    int64_t behind=object_dist(obj,guide)/TOWN_CATCH_UP_DISTANCE;
    return boost*(1+(int)(behind<TOWN_CATCH_UP_LIMIT?behind:TOWN_CATCH_UP_LIMIT));
}

/* Companions otherwise notice that their guide has left, or is no longer within
 * a short walk, only at their next heartbeat, up to five seconds later. */
static bool town_companion_behind(int64_t obj)
{
    int64_t target=modern_party_follow_target(obj,critter_leader_get(obj));
    if(!target || !anim_pace_guide(obj,target) || !critter_is_active(obj)
        || object_dist(obj,target)<=TOWN_FOLLOW_DISTANCE)return false;
    if(obj_field_int32_get(obj,OBJ_F_TYPE)==OBJ_TYPE_NPC
        && (obj_field_int32_get(obj,OBJ_F_NPC_FLAGS)&ONF_AI_WAIT_HERE))return false;
    int anim=tig_art_id_anim_get(obj_field_int32_get(obj,OBJ_F_CURRENT_AID));
    if(anim==TIG_ART_ANIM_STAND || (anim==TIG_ART_ANIM_WALK && critter_fatigue_current(obj)>0
        && critter_encumbrance_level_get(obj)<ENCUMBRANCE_LEVEL_SIGNIFICANT))anim_goal_follow_obj(obj,target);
    return true;
}

void modern_map_travel_follow_tick(const int64_t* members,int count)
{
    static Uint64 next_check;
    Uint64 now=SDL_GetTicks();
    if((!town_travel_actor && !town_arrived_actor && modern_ui_running_speed()<2) || now<next_check || sub_45B300()
        || dialog_ui_is_local_pc_in_dialog())return;
    next_check=now+TOWN_FOLLOW_CHECK_MS;
    bool behind=town_companion_behind(player_get_local_pc_obj());
    for(int i=0;i<count;i++)if(town_companion_behind(members[i]))behind=true;
    if(!behind)town_arrived_actor=OBJ_HANDLE_NULL;
}

static bool modern_town_route_start(void)
{
    WmapRoute* route=&wmap_ui_routes[WMAP_ROUTE_TYPE_TOWN];
    if(route->length<=0)return true;
    int64_t actor=combat_input_actor();
    if(!actor || combat_turn_based_is_active() || combat_critter_is_combat_mode_active(actor)){
        town_route_feedback();return true;
    }
    int64_t from=obj_field_int64_get(actor,OBJ_F_LOCATION);
    for(int i=0;i<route->length;i++) {
        if(!anim_preview_route_segment(actor,from,route->waypoints[i].loc)) {
            town_route_feedback();return true;
        }
        from=route->waypoints[i].loc;
    }
    /* Own a snapshot: reopening or editing the map must not mutate a journey. */
    int64_t* points=malloc((size_t)route->length*sizeof(*points));
    if(!points){town_route_feedback();return true;}
    for(int i=0;i<route->length;i++)points[i]=route->waypoints[i].loc;
    if(!town_route_move(actor,points[0])) {
        free(points);town_route_feedback();return true;
    }
    modern_map_route_cancel_tracking();
    town_travel_points=points;town_travel_count=route->length;town_travel_next=1;
    town_travel_actor=actor;town_travel_destination=points[0];
    town_travel_map=map_current_map();town_travel_idle_since=0;
    combat_log_control(player_get_local_pc_obj(),actor,"town_route_start");
    sub_436D20(0x80000,0);wmap_ui_close();
    return true;
}

void modern_map_route_tick(void)
{
    if(!town_travel_actor)return;
    int64_t actor=town_travel_actor;
    if(!obj_handle_is_valid(actor) || map_current_map()!=town_travel_map
        || combat_turn_based_is_active() || combat_critter_is_combat_mode_active(actor)) {
        modern_map_route_cancel_tracking();return;
    }
    /* Someone started a conversation on the way: nothing blocks the path. */
    if(dialog_ui_is_local_pc_in_dialog()){modern_map_route_cancel_tracking();return;}
    int64_t input=combat_input_actor();
    if(input!=actor){
        combat_log_control(actor,input,"town_route_control_changed");
        modern_map_route_cancel_tracking();return;
    }
    /* Let the current movement finish before feeding the next segment. This
       avoids the native animation stack's six-waypoint limit. */
    if(sub_423300(actor,NULL) && !anim_is_idle(actor)){town_travel_idle_since=0;return;}
    if(obj_field_int64_get(actor,OBJ_F_LOCATION)==town_travel_destination) {
        if(town_travel_next==town_travel_count) {
            modern_map_route_cancel_tracking();
            town_arrived_actor=actor;town_arrived_until=SDL_GetTicks()+TOWN_ARRIVAL_WAIT_MS;
            return;
        }
        int64_t next=town_travel_points[town_travel_next];
        if(!anim_preview_route_segment(actor,town_travel_destination,next)
            || !town_route_move(actor,next)) {
            modern_map_route_cancel_tracking();town_route_feedback();return;
        }
        /* A new movement animation does not inherit the previous camera flag. */
        sub_436D20(0x80000,0);
        town_travel_destination=next;town_travel_next++;town_travel_idle_since=0;
        return;
    }
    if(!town_travel_idle_since){town_travel_idle_since=SDL_GetTicks();return;}
    if(SDL_GetTicks()-town_travel_idle_since>=750) {
        modern_map_route_cancel_tracking();town_route_feedback();
    }
}
