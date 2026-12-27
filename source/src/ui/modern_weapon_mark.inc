/* A padlock on each weapon a companion keeps at the player's request. Clicking
 * it lets the companion choose again. */
enum { WEAPON_MARK_ACTION=2450, WEAPON_MARK_LIMIT=16 };
static int64_t weapon_marks[WEAPON_MARK_LIMIT];
static SDL_FRect weapon_mark_rects[WEAPON_MARK_LIMIT];
static int weapon_mark_count,weapon_mark_pressed=-1;

static void weapon_mark(int64_t item,SDL_FRect area)
{
    if(weapon_mark_count==WEAPON_MARK_LIMIT || button_count>=MAX_BUTTONS || !modern_weapon_choice_marked(item))return;
    /* The other corners hold stack counts, weights and barter warnings. */
    SDL_FRect r={area.x+area.w-30,area.y+area.h-30,28,28};
    /* Part of a scrolled item can lie outside the visible grid. */
    SDL_Rect clip;
    if(SDL_RenderClipEnabled(renderer) && SDL_GetRenderClipRect(renderer,&clip)
        && (r.y<clip.y || r.y+r.h>clip.y+clip.h+1))return;
    SDL_Color color=inside(r,mouse_x,mouse_y)?MENU_IVORY:GOLD,dark={28,16,8,255};
    /* Solid shapes: hairlines disappear when the canvas is scaled down. */
    fill(r,color);
    fill((SDL_FRect){r.x+3,r.y+3,22,22},dark);
    fill((SDL_FRect){r.x+8,r.y+5,12,9},color);
    fill((SDL_FRect){r.x+11,r.y+8,6,6},dark);
    fill((SDL_FRect){r.x+6,r.y+13,16,10},color);
    fill((SDL_FRect){r.x+13,r.y+16,2,4},dark);
    buttons[button_count++]=(Button){r,WEAPON_MARK_ACTION+weapon_mark_count,!inven_ui_drag_item_obj_get()};
    weapon_mark_rects[weapon_mark_count]=r;
    weapon_marks[weapon_mark_count++]=item;
}
static void weapon_mark_hint(void)
{
    if(inven_ui_drag_item_obj_get())return;
    for(int i=0;i<weapon_mark_count;i++){
        SDL_FRect r=weapon_mark_rects[i];
        if(inside(r,mouse_x,mouse_y))
            hud_control_hint(tr("Arme choisie. Cliquez pour laisser le compagnon décider.",
                "Chosen weapon. Click to let the companion decide."),r,r.x+r.w/2,420);
    }
}
static bool weapon_mark_action(int action)
{
    int index=action-WEAPON_MARK_ACTION;
    if(index<0 || index>=WEAPON_MARK_LIMIT)return false;
    if(index<weapon_mark_count && !inven_ui_drag_item_obj_get() && obj_handle_is_valid(weapon_marks[index]))
        modern_weapon_choice_clear(weapon_marks[index]);
    return true;
}
/* Take the click before the item underneath starts a drag. */
static bool weapon_mark_event(SDL_Event* event)
{
    if((event->type!=SDL_EVENT_MOUSE_BUTTON_DOWN && event->type!=SDL_EVENT_MOUSE_BUTTON_UP)
        || event->button.button!=SDL_BUTTON_LEFT)return false;
    int action=intgame_mode_get()==INTGAME_MODE_QUANTITY?-1:hit(mouse_x,mouse_y);
    bool over=action>=WEAPON_MARK_ACTION && action<WEAPON_MARK_ACTION+weapon_mark_count;
    if(event->type==SDL_EVENT_MOUSE_BUTTON_DOWN){
        weapon_mark_pressed=over?action:-1;
        return over;
    }
    int pressed=weapon_mark_pressed;
    weapon_mark_pressed=-1;
    if(over && action==pressed)pending_action=action;
    return pressed>=0;
}
