/* The two classic buttons that repeat the hero's latest menu spell or skill. */
static void recent_action_paint(Hotkey* hk,SDL_FRect r,bool usable)
{
    fill(r,(SDL_Color){96,68,33,255});
    outline(r,(SDL_Color){174,132,68,255});
    SDL_FRect well={r.x+2,r.y+2,r.w-4,r.h-4};
    fill(well,(SDL_Color){12,13,9,255});
    if(!hk)return;
    draw_quickslot_item(hk,well);
    if(!usable)fill(well,(SDL_Color){0,0,0,150});
}

/* Fatigue is what the hero would pay. The reason is empty when affordable. */
static const char* recent_action_shortage(int64_t hero,Hotkey* hk,int* fatigue)
{
    *fatigue=0;
    if(hk->type!=HOTKEY_SPELL)return "";
    bool resources=modern_spell_resources(hero,hk->data,fatigue);
    if(hero==combat_input_actor() && !selector_spell_ap(hero))return tr("PA insuffisants","Insufficient AP");
    return resources?"":tr("Fatigue insuffisante","Insufficient fatigue");
}

static void draw_recent_actions(bool available)
{
    /* At the bottom left, as in the original: beside the combat button. */
    const float rows[]={18,102};
    int64_t hero=player_get_local_pc_obj();
    for(int i=0;i<2;i++) {
        SDL_FRect r=bottom_bar_rect(314,rows[i],80,80);
        Hotkey* hk=modern_recent_action_get(i);
        int fatigue;
        bool usable=available && hk && hero==combat_input_actor() && !*recent_action_shortage(hero,hk,&fatigue);
        recent_action_paint(hk,r,usable);
        if(usable)top_bar_control(r,RECENT_ACTION+i,true);
        else if(button_count<MAX_BUTTONS)buttons[button_count++]=(Button){r,RECENT_ACTION+i,false};
    }
}

static bool recent_action_hint(int action,char* hint,size_t capacity)
{
    if(action!=RECENT_ACTION && action!=RECENT_ACTION+1)return false;
    hint[0]=0;
    Hotkey* hk=modern_recent_action_get(action-RECENT_ACTION);
    if(!hk)return true;
    int64_t hero=player_get_local_pc_obj();
    if(hero!=combat_input_actor() && combat_input_actor()) {
        /* A companion is selected: say whose action this is. */
        SDL_strlcat(hint,actor_name(hero),capacity);
        SDL_strlcat(hint," : ",capacity);
    }
    SDL_strlcat(hint,game_text(hk->type==HOTKEY_SPELL?spell_name(hk->data):sub_57A700(hk->data)),capacity);
    char part[256];
    if(action==RECENT_ACTION) {
        snprintf(part,sizeof(part)," [%s]",key_name(KB_LAST));
        SDL_strlcat(hint,part,capacity);
    }
    if(hk->type!=HOTKEY_SPELL)return true;
    int fatigue;const char* shortage=recent_action_shortage(hero,hk,&fatigue);
    if(combat_turn_based_is_active()) {
        snprintf(part,sizeof(part),"  ·  4 %s",tactical_text(TC_AP));
        SDL_strlcat(hint,part,capacity);
    }
    snprintf(part,sizeof(part),"  ·  %s %d",game_text(modern_intgame_text(44)),fatigue);
    SDL_strlcat(hint,part,capacity);
    if(*shortage) {
        SDL_strlcat(hint,"  ·  ",capacity);
        SDL_strlcat(hint,shortage,capacity);
    }
    return true;
}
