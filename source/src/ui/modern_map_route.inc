/* Modern labels select a location's exact centre. Some known locations (passes)
 * have a blocked centre: approach on a reachable neighbouring sector, then let
 * the native mouse-up destination snap enter the location as usual. */
static void modern_world_route_approach(WmapCoords* target)
{
    int64_t pc = player_get_local_pc_obj(), location;
    sub_561800(target, &location);
    int area = area_get_nearest_known_area(location, pc, qword_66D850);
    if (area <= 0) return;
    WmapCoords centre;
    sub_561490(area_get_location(area), &centre);
    if (target->x != centre.x || target->y != centre.y
        || !sector_is_blocked(sector_id_from_loc(location))) return;

    WmapRoute* route = &wmap_ui_routes[WMAP_ROUTE_TYPE_WORLD];
    int start = 0;
    int64_t from;
    if (route->length) {
        WmapRouteWaypoint* previous = &route->waypoints[route->length - 1];
        from = previous->loc;
        start = previous->start + previous->steps;
    } else {
        sub_561800(&wmap_ui_mode_info[WMAP_UI_MODE_WORLD].field_3C, &from);
    }
    if (start >= 5000) return;
    int8_t rotations[5000];
    WmapInfo* info = &wmap_ui_mode_info[WMAP_UI_MODE_WORLD];
    enum { WORLD_APPROACH_MAX = 128 };
    int64_t sectors[WORLD_APPROACH_MAX];
    WmapCoords approaches[WORLD_APPROACH_MAX];
    int count = 0;
    for (int radius = 1; radius <= qword_66D850 / 64; radius++) {
        int best = INT_MAX;
        WmapCoords approach = *target;
        for (int dx = -radius; dx <= radius; dx++) {
            for (int dy = -radius; dy <= radius; dy++) {
                if (abs(dx) != radius && abs(dy) != radius) continue;
                WmapCoords candidate = { centre.x + dx, centre.y + dy };
                if (candidate.x < 0 || candidate.y < 0
                    || candidate.x >= info->map_width || candidate.y >= info->map_height) continue;
                int64_t to;
                sub_561800(&candidate, &to);
                if (sector_is_blocked(sector_id_from_loc(to))
                    || area_get_nearest_known_area(to, pc, qword_66D850) != area) continue;
                WmapPathInfo path = {0};
                path.from = sector_id_from_loc(from);
                path.to = sector_id_from_loc(to);
                path.max_rotations = 5000 - start;
                path.rotations = rotations;
                if (count < WORLD_APPROACH_MAX) {
                    sectors[count] = path.to;
                    approaches[count++] = candidate;
                }
                int steps = wmap_path_make_direct(&path);
                if (steps > 0 && steps < best) { best = steps; approach = candidate; }
            }
        }
        if (best != INT_MAX) { *target = approach; return; }
    }
    /* None is near: look over the whole map, once for all of them. */
    WmapPathInfo path = { .from = sector_id_from_loc(from), .max_rotations = 5000 - start, .rotations = rotations };
    if (wmap_path_search(&path, sectors, count) == 0) return;
    for (int i = 0; i < count; i++) {
        if (sectors[i] == path.to) { *target = approaches[i]; return; }
    }
}

enum {TOWN_ROUTE_SPAN=PATH_ROUTE_MAX_STEPS, TOWN_ROUTE_PROBES=128};
typedef struct TownRouteSearch {
    int64_t actor;
    int probes;
    Uint64 deadline;
} TownRouteSearch;

static int64_t town_route_distance(int64_t from,int64_t to)
{
    int64_t dx=(int64_t)LOCATION_GET_X(to)-LOCATION_GET_X(from);
    int64_t dy=(int64_t)LOCATION_GET_Y(to)-LOCATION_GET_Y(from);
    if(dx<0)dx=-dx;
    if(dy<0)dy=-dy;
    return dx>dy?dx:dy;
}

static int town_route_plan(TownRouteSearch* search,int64_t from,int64_t to,int slots,int64_t* points)
{
    int64_t distance=town_route_distance(from,to);
    if(slots<=0 || !distance || distance>TOWN_ROUTE_SPAN*slots
        || search->probes>=TOWN_ROUTE_PROBES || SDL_GetTicks()>=search->deadline)return 0;
    if(distance<=TOWN_ROUTE_SPAN) {
        search->probes++;
        bool valid=anim_preview_route_segment(search->actor,from,to);
        if(SDL_GetTicks()>=search->deadline)return 0;
        if(valid){points[0]=to;return 1;}
    }
    if(slots==1)return 0;
    int64_t dx=(int64_t)LOCATION_GET_X(to)-LOCATION_GET_X(from);
    int64_t dy=(int64_t)LOCATION_GET_Y(to)-LOCATION_GET_Y(from);
    int64_t stride=distance>TOWN_ROUTE_SPAN?TOWN_ROUTE_SPAN:distance/2;
    const int offsets[][2]={{0,0},{1,0},{-1,0},{0,1},{0,-1},{1,1},{1,-1},{-1,1},{-1,-1}};
    /* A long straight-line leg may need a detour exceeding the path buffer.
     * Retry shorter legs instead of retaining the old mandatory 32-tile grid. */
    while(stride>0){
        int64_t x=LOCATION_GET_X(from)+dx*stride/distance;
        int64_t y=LOCATION_GET_Y(from)+dy*stride/distance;
        for(int candidate=0;candidate<25;candidate++) {
            if(search->probes>=TOWN_ROUTE_PROBES || SDL_GetTicks()>=search->deadline)return 0;
            int index=candidate?(candidate-1)%8+1:0;
            int radius=candidate?((candidate-1)/8+1)*4:0;
            int64_t nx=x+offsets[index][0]*radius,ny=y+offsets[index][1]*radius;
            if(nx<0 || ny<0 || nx>UINT32_MAX || ny>UINT32_MAX)continue;
            int64_t next=location_make(nx,ny);
            int64_t remaining=town_route_distance(next,to);
            if(next==from || !remaining || remaining>=distance || remaining>TOWN_ROUTE_SPAN*(slots-1)
                || town_route_distance(from,next)>TOWN_ROUTE_SPAN)continue;
            search->probes++;
            bool valid=anim_preview_route_segment(search->actor,from,next);
            if(SDL_GetTicks()>=search->deadline)return 0;
            if(!valid)continue;
            int count=town_route_plan(search,next,to,slots-1,points+1);
            if(count){points[0]=next;return count+1;}
        }
        stride/=2;
    }
    return 0;
}

/* Local routes are runtime-only; the world route keeps its native 30 slots. */
static bool town_route_reserve(WmapRoute* route,int extra)
{
    if(extra<0 || route->length>INT_MAX-extra)return false;
    int needed=route->length+extra;
    if(needed<=route->capacity)return true;
    int capacity=needed<=INT_MAX/2?needed*2:needed;
    if((size_t)capacity>SIZE_MAX/sizeof(*route->waypoints))return false;
    WmapRouteWaypoint* points=malloc((size_t)capacity*sizeof(*points));
    if(!points)return false;
    memcpy(points,route->waypoints,(size_t)route->length*sizeof(*points));
    if(route->waypoints!=route->initial_waypoints)free(route->waypoints);
    route->waypoints=points;route->capacity=capacity;
    return true;
}

/* A sign can stand on a blocked tile. Go to the tile beside it instead, first
 * on the side the route comes from. */
static int town_route_approach(TownRouteSearch* search,int64_t from,int64_t to,int64_t* points)
{
    int64_t distance=town_route_distance(from,to);
    search->deadline=SDL_GetTicks()+250;
    for(int beyond=0;beyond<2;beyond++)for(int dy=-1;dy<=1;dy++)for(int dx=-1;dx<=1;dx++) {
        int64_t x=(int64_t)LOCATION_GET_X(to)+dx,y=(int64_t)LOCATION_GET_Y(to)+dy;
        if((!dx && !dy) || x<0 || y<0 || x>UINT32_MAX || y>UINT32_MAX)continue;
        int64_t next=location_make(x,y);
        if(next==from || (town_route_distance(from,next)>distance)!=beyond)continue;
        if(SDL_GetTicks()>=search->deadline)return 0;
        search->probes=0;
        int count=town_route_plan(search,from,next,TOWN_ROUTE_PROBES,points);
        if(count)return count;
    }
    return 0;
}

/* When going closer with every leg finds no way, look for one over the whole
 * town, then cut it into legs that a character can walk. The exact tile may be
 * taken, which the map does not show: the ones around it will do. */
static int town_route_journey(int64_t actor,int64_t from,int64_t to,int64_t* points)
{
    enum {LEG=150,BUDGET_MS=1800};
    static int8_t rotations[PATH_JOURNEY_MAX_STEPS];
    int64_t goals[25],reached;
    int goal_count=0;
    for(int dy=-2;dy<=2;dy++)for(int dx=-2;dx<=2;dx++) {
        int64_t x=(int64_t)LOCATION_GET_X(to)+dx,y=(int64_t)LOCATION_GET_Y(to)+dy;
        if(x<0 || y<0 || x>UINT32_MAX || y>UINT32_MAX)continue;
        int64_t goal=location_make(x,y);
        if(goal!=from && !tile_is_blocking(goal,false))goals[goal_count++]=goal;
    }
    int steps=anim_preview_journey(actor,from,goals,goal_count,rotations,PATH_JOURNEY_MAX_STEPS,BUDGET_MS,&reached);
    int count=0,step=0;
    while(step<steps) {
        int leg=steps-step<LEG?steps-step:LEG;
        int64_t next=from;
        /* A leg on its own may be judged otherwise at its end: try a shorter one. */
        for(;leg>0;leg/=2) {
            next=from;
            for(int i=0;i<leg;i++)if(!location_in_dir(next,rotations[step+i],&next))return 0;
            if(anim_preview_route_segment(actor,from,next))break;
        }
        if(!leg || count==TOWN_ROUTE_PROBES)return 0;
        points[count++]=next;
        /* To the exact tile when it can be entered after all. */
        if(step+leg==steps && next!=to && from!=to && anim_preview_route_segment(actor,from,to))points[count-1]=to;
        from=next;step+=leg;
    }
    return count;
}

/* The way as it will be walked: where it starts, turns and ends. Kept between
 * frames, so that only a new part of the route is searched. */
typedef struct TownLineLeg { int64_t to; int end; } TownLineLeg;
static struct {
    int64_t actor,from;
    int64_t* turns;
    TownLineLeg* legs;
    int turn_count,turn_capacity,leg_count,leg_capacity;
    Uint64 checked;
} town_line;

static bool town_line_grow(void** items,size_t size,int* capacity,int needed)
{
    if(needed<=*capacity)return true;
    int next=*capacity?*capacity*2:256;
    void* grown=realloc(*items,(size_t)next*size);
    if(!grown)return false;
    *items=grown;*capacity=next;
    return true;
}

static bool town_line_turn(int64_t loc)
{
    if(!town_line_grow((void**)&town_line.turns,sizeof(*town_line.turns),&town_line.turn_capacity,town_line.turn_count+1))return false;
    town_line.turns[town_line.turn_count++]=loc;
    return true;
}

static void town_line_update(void)
{
    WmapRoute* route=&wmap_ui_routes[WMAP_ROUTE_TYPE_TOWN];
    int64_t actor=combat_input_actor();
    if(!actor || !route->length){town_line.leg_count=town_line.turn_count=0;return;}
    int64_t from=obj_field_int64_get(actor,OBJ_F_LOCATION);
    /* Somebody walking while the map is open does not search in every frame. */
    if(town_line.leg_count && (actor!=town_line.actor || (from!=town_line.from && SDL_GetTicks()-town_line.checked>=500)))
        town_line.leg_count=0;
    int same=0;
    while(same<town_line.leg_count && same<route->length && town_line.legs[same].to==route->waypoints[same].loc)same++;
    town_line.leg_count=same;
    if(!same) {
        town_line.actor=actor;town_line.from=from;town_line.checked=SDL_GetTicks();town_line.turn_count=0;
        if(!town_line_turn(from))return;
    } else town_line.turn_count=town_line.legs[same-1].end;
    for(int i=same;i<route->length;i++) {
        int8_t rotations[PATH_ROUTE_MAX_STEPS];
        int64_t at=i?route->waypoints[i-1].loc:from,to=route->waypoints[i].loc;
        int steps=anim_preview_route_steps(actor,at,to,rotations,PATH_ROUTE_MAX_STEPS);
        for(int step=0;step+1<steps;step++) {
            location_in_dir(at,rotations[step],&at);
            if(rotations[step+1]!=rotations[step] && !town_line_turn(at))return;
        }
        if(!town_line_turn(to)
            || !town_line_grow((void**)&town_line.legs,sizeof(*town_line.legs),&town_line.leg_capacity,town_line.leg_count+1))return;
        town_line.legs[town_line.leg_count++]=(TownLineLeg){to,town_line.turn_count};
    }
}

/* Index 0 is where the way starts, and brings the line up to date. */
bool modern_map_local_turn(int index,int* x,int* y)
{
    if(!wmap_ui_created || wmap_ui_mode!=WMAP_UI_MODE_TOWN)return false;
    if(!index)town_line_update();
    if(index<0 || index>=town_line.turn_count)return false;
    townmap_loc_to_coords(&wmap_ui_tmi,town_line.turns[index],x,y);
    return true;
}

static bool modern_town_route_add(WmapCoords* coords)
{
    WmapRoute* route=&wmap_ui_routes[WMAP_ROUTE_TYPE_TOWN];
    int64_t actor=combat_input_actor();
    if(!actor || combat_turn_based_is_active())return false;
    int64_t from=route->length?route->waypoints[route->length-1].loc:obj_field_int64_get(actor,OBJ_F_LOCATION);
    /* The search budget bounds work per click, not the accumulated route. */
    int64_t to,points[TOWN_ROUTE_PROBES];
    townmap_coords_to_loc(&wmap_ui_tmi,coords->x,coords->y,&to);
    if(from==to)return false;
    TownRouteSearch search={.actor=actor,.deadline=SDL_GetTicks()+250};
    int slots=TOWN_ROUTE_PROBES;
    int count=town_route_plan(&search,from,to,slots,points);
    if(!count && modern_town_place_at(coords))count=town_route_approach(&search,from,to,points);
    if(!count)count=town_route_journey(actor,from,to,points);
    if(!count || !town_route_reserve(route,count)) {
        MesFileEntry entry={.num=610};
        mes_get_msg(wmap_ui_worldmap_mes_file,&entry);
        UiMessage message={.type=UI_MSG_TYPE_FEEDBACK,.str=entry.str};
        intgame_message_window_display_msg(&message);
        return false;
    }
    for(int i=0;i<count;i++) {
        int index=route->length;
        WmapRouteWaypoint* waypoint=&route->waypoints[index];
        *waypoint=(WmapRouteWaypoint){.loc=points[i],.steps=1,.field_4=-1,.automatic=i<count-1};
        townmap_loc_to_coords(&wmap_ui_tmi,points[i],&waypoint->coords.x,&waypoint->coords.y);
        if(i==count-1)waypoint->coords=*coords;
        dword_5C9AD8=index;
        sub_5648E0(index,route->field_3C4,false);
        route->length++;
    }
    sub_5649C0();
    wmap_ui_mode_info[wmap_ui_mode].refresh();
    return true;
}
