static int64_t town_travel_actor,town_travel_destination;
static int64_t* town_travel_points;
static int town_travel_count,town_travel_next,town_travel_map;
static Uint64 town_travel_idle_since;
/* After an arrival, the traveller whose companions may still be on their way. */
static int64_t town_arrived_actor;
static Uint64 town_arrived_until;
enum {TOWN_ARRIVAL_WAIT_MS=10000,TOWN_CATCH_UP_DISTANCE=7,TOWN_CATCH_UP_LIMIT=3};
static unsigned town_travel_journey;

void modern_map_route_cancel_tracking(void)
{
    free(town_travel_points);town_travel_points=NULL;
    town_travel_count=town_travel_next=0;
    town_travel_actor=town_arrived_actor=OBJ_HANDLE_NULL;town_travel_idle_since=0;
}

unsigned modern_map_journey(int64_t actor)
{
    return actor && actor==town_travel_actor?town_travel_journey:0;
}

static void town_route_feedback(void)
{
    MesFileEntry entry={.num=610};mes_get_msg(wmap_ui_worldmap_mes_file,&entry);
    UiMessage message={.type=UI_MSG_TYPE_FEEDBACK,.str=entry.str};
    intgame_message_window_display_msg(&message);
}

/* 1x is the usual pace, which follows Always Run. Faster ones multiply running, as the running speed option does. */
static bool town_route_move(int64_t actor,int64_t to)
{
    int speed=tig_net_is_active()?0:modern_ui_travel_speed();
    if(speed<2)return anim_goal_move_to_tile(actor,to);
    if(critter_encumbrance_level_get(actor)<ENCUMBRANCE_LEVEL_SIGNIFICANT)
        return anim_goal_run_to_tile(actor,to);
    return anim_goal_walk_to_tile(actor,to);
}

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
    int boost=modern_ui_travel_speed();
    if(obj==guide)return boost;
    /* A companion too loaded to run, or held up on the way, closes the gap: one
     * more share of steps for every few tiles behind. */
    int64_t behind=object_dist(obj,guide)/TOWN_CATCH_UP_DISTANCE;
    return boost*(1+(int)(behind<TOWN_CATCH_UP_LIMIT?behind:TOWN_CATCH_UP_LIMIT));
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
    if(!++town_travel_journey)town_travel_journey=1;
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

int64_t modern_map_travel_actor(void) {return town_travel_actor;}
