/* The log's borders resize it: the bottom stays above its button or the fight's
 * bar, and both sides move together around the middle. */
enum { LOG_BORDER_SIDE = 1, LOG_BORDER_TOP = 2, LOG_WIDTH_MIN = 420, LOG_HEIGHT_MIN = 140, LOG_HEIGHT = 318, LOG_SCREEN_TOP = 84, LOG_PORTRAITS = 120 };
static int tactical_log_drag;
static bool tactical_log_drag_pad;

/* A smaller screen limits the window without forgetting the chosen size. */
static SDL_FRect tactical_log_sized(SDL_FRect bar,float bottom)
{
    float widest=fmaxf(bar.w,canvas_w-2*LOG_PORTRAITS),tallest=fmaxf(LOG_HEIGHT_MIN,bottom-LOG_SCREEN_TOP);
    float w=log_width?SDL_clamp((float)log_width,LOG_WIDTH_MIN,widest):bar.w;
    float h=fminf(log_height?fmaxf((float)log_height,LOG_HEIGHT_MIN):LOG_HEIGHT,tallest);
    return (SDL_FRect){bar.x+(bar.w-w)/2,bottom-h,w,h};
}

static int tactical_log_border(float x,float y)
{
    const float out=8,in=4;
    SDL_FRect r=tactical_log_rect();
    if(!tactical_log_open || !inside((SDL_FRect){r.x-out,r.y-out,r.w+2*out,r.h+out},x,y))return 0;
    int border=x<r.x+in || x>=r.x+r.w-in?LOG_BORDER_SIDE:0;
    if(y<r.y+in)border|=LOG_BORDER_TOP;
    return border;
}

static void tactical_log_resize(float x,float y)
{
    SDL_FRect r=tactical_log_rect(),bar=bottom_bar_rect(0,0,BOTTOM_BAR_SOURCE_WIDTH,BOTTOM_BAR_SOURCE_HEIGHT);
    float bottom=r.y+r.h;
    if(tactical_log_drag&LOG_BORDER_SIDE)log_width=SDL_max(1,(int)(2*fabsf(x-r.x-r.w/2)));
    if(tactical_log_drag&LOG_BORDER_TOP)log_height=SDL_max(1,(int)(bottom-y));
    /* Remember what is shown, not how far the pointer went. */
    r=tactical_log_sized(bar,bottom);
    if(tactical_log_drag&LOG_BORDER_SIDE)log_width=(int)r.w;
    if(tactical_log_drag&LOG_BORDER_TOP)log_height=(int)r.h;
}

static void tactical_log_drag_end(void)
{
    if(!tactical_log_drag)return;
    tactical_log_drag=0;tactical_log_drag_pad=false;save_settings();
}

static bool tactical_log_drag_event(SDL_Event* event)
{
    bool button=event->type==SDL_EVENT_MOUSE_BUTTON_DOWN || event->type==SDL_EVENT_MOUSE_BUTTON_UP;
    if((!button && event->type!=SDL_EVENT_MOUSE_MOTION) || tactical_log_drag_pad)return false;
    int w,h;SDL_GetWindowSize(window,&w,&h);
    if(w<=0 || h<=0)return false;
    float x=(button?event->button.x:event->motion.x)*canvas_w/w,y=(button?event->button.y:event->motion.y)*canvas_h/h;
    if(event->type==SDL_EVENT_MOUSE_BUTTON_DOWN) {
        if(event->button.button!=SDL_BUTTON_LEFT || !(tactical_log_drag=tactical_log_border(x,y)))return false;
        SDL_CaptureMouse(true);
    } else if(!tactical_log_drag)return false;
    else if(event->type==SDL_EVENT_MOUSE_MOTION && (event->motion.state&SDL_BUTTON_LMASK))tactical_log_resize(x,y);
    else if(!button || event->button.button==SDL_BUTTON_LEFT) {
        /* Also when the release was lost, for example to another screen. */
        SDL_CaptureMouse(false);tactical_log_drag_end();
        if(!button)return false;
    }
    mouse_x=x;mouse_y=y;
    return true;
}

/* A held on a border, with the pointer following the stick. True while it lasts. */
static bool tactical_log_drag_controller(bool pressed,bool held)
{
    if(pressed && !tactical_log_drag && (tactical_log_drag=tactical_log_border(mouse_x,mouse_y)))tactical_log_drag_pad=true;
    if(!tactical_log_drag_pad)return false;
    if(held && tactical_log_open)tactical_log_resize(mouse_x,mouse_y);
    else tactical_log_drag_end();
    return true;
}

static void draw_tactical_log_border(SDL_FRect r)
{
    int border=tactical_log_drag?tactical_log_drag:tactical_log_border(mouse_x,mouse_y);
    fill((SDL_FRect){r.x+r.w/2-28,r.y+3,56,3},border&LOG_BORDER_TOP?GOLD:MUTED);
    if(border&LOG_BORDER_TOP)fill((SDL_FRect){r.x,r.y-2,r.w,4},GOLD);
    if(border&LOG_BORDER_SIDE) {
        fill((SDL_FRect){r.x-2,r.y,4,r.h},GOLD);
        fill((SDL_FRect){r.x+r.w-2,r.y,4,r.h},GOLD);
    }
}
