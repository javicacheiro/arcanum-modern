/* Physical bindings: labels follow the active SDL keyboard layout. */
enum {KB_INVENTORY,KB_JOURNAL,KB_CHARACTER,KB_MAP,KB_SPELLS,KB_SKILLS,
    KB_SCHEMATICS,KB_REST,KB_STEALTH,KB_STEAL,KB_END,
    KB_UP,KB_LEFT,KB_DOWN,KB_RIGHT,KB_COMBAT,KB_SORT,KB_LAST,KB_MODE,KB_HUD,KB_PARTY_PREVIOUS,KB_PARTY_NEXT,
    /* Engine commands: the assigned key is delivered as its original key. */
    KB_QUICK_SAVE,KB_QUICK_LOAD,KB_BARS,KB_SCREENSHOT,KB_OPTIONS,KB_CENTER,KB_AIM_HEAD,KB_AIM_ARM,KB_AIM_LEG,
    KB_INTERFACE,KB_RUN,KB_FORCE_ATTACK,KB_COUNT};
enum {KEY_SHIFT=1<<16,KEY_MOUSE=1<<17};
static int key_binding[KB_COUNT];
/* Original shortcuts, with A/S/W moved to leave physical WASD available. */
static const int key_defaults[]={SDL_SCANCODE_I,SDL_SCANCODE_L,SDL_SCANCODE_C,SDL_SCANCODE_G,
    SDL_SCANCODE_M,SDL_SCANCODE_K,SDL_SCANCODE_T,SDL_SCANCODE_H,SDL_SCANCODE_H|KEY_SHIFT,SDL_SCANCODE_P,
    SDL_SCANCODE_E,SDL_SCANCODE_W,SDL_SCANCODE_A,SDL_SCANCODE_S,SDL_SCANCODE_D,SDL_SCANCODE_R,KEY_MOUSE|SDL_BUTTON_MIDDLE,SDL_SCANCODE_A|KEY_SHIFT,SDL_SCANCODE_SPACE,
    SDL_SCANCODE_U,SDL_SCANCODE_LEFTBRACKET,SDL_SCANCODE_RIGHTBRACKET,
    SDL_SCANCODE_F7,SDL_SCANCODE_F8,SDL_SCANCODE_F10,SDL_SCANCODE_F12,SDL_SCANCODE_O,SDL_SCANCODE_HOME,
    SDL_SCANCODE_COMMA,SDL_SCANCODE_PERIOD,SDL_SCANCODE_SLASH,SDL_SCANCODE_F9,SDL_SCANCODE_X,SDL_SCANCODE_LSHIFT};
static const int key_legacy_defaults[]={SDL_SCANCODE_I,SDL_SCANCODE_J,SDL_SCANCODE_C,SDL_SCANCODE_G,
    SDL_SCANCODE_M,SDL_SCANCODE_K,SDL_SCANCODE_T,SDL_SCANCODE_R,SDL_SCANCODE_H,SDL_SCANCODE_P,
    SDL_SCANCODE_E,SDL_SCANCODE_W,SDL_SCANCODE_A,SDL_SCANCODE_S,SDL_SCANCODE_D,SDL_SCANCODE_SPACE|KEY_SHIFT,KEY_MOUSE|SDL_BUTTON_MIDDLE};
/* Display order is independent of the persisted binding IDs. */
enum {KEY_ROWS_PER_PAGE=10};
static const int key_display_order[KB_COUNT]={KB_INVENTORY,KB_SORT,KB_JOURNAL,KB_CHARACTER,
    KB_MAP,KB_SPELLS,KB_SKILLS,KB_SCHEMATICS,KB_REST,KB_STEALTH,KB_STEAL,KB_END,
    KB_COMBAT,KB_MODE,KB_LAST,KB_FORCE_ATTACK,KB_AIM_HEAD,KB_AIM_ARM,KB_AIM_LEG,
    KB_UP,KB_LEFT,KB_DOWN,KB_RIGHT,KB_RUN,KB_CENTER,KB_PARTY_PREVIOUS,KB_PARTY_NEXT,
    KB_QUICK_SAVE,KB_QUICK_LOAD,KB_OPTIONS,KB_SCREENSHOT,KB_HUD,KB_BARS,KB_INTERFACE};
/* The menus fill 400-699, so the rows have a range of their own. */
enum {KEY_ACTION=3100};
static int key_action(int i){return KEY_ACTION+i;}
static bool key_row_action(int action){return action>=KEY_ACTION && action<KEY_ACTION+KB_COUNT;}
static int key_edit=-1,key_page,key_mouse_capture;
static char key_status[256];
static const char* tr(const char* fr,const char* en)
{return modern_ui_translate(fr,en);}
static const char* combat_mode_text(int mode)
{
    MesFileEntry entry={.num=mode};
    if(combat_mode_file!=MES_FILE_HANDLE_INVALID && mes_search(combat_mode_file,&entry))return game_text(entry.str);
    return tr("Changer de mode de combat","Switch combat mode");
}
static const char* key_label(int i)
{
    const int labels[]={1006,1004,1005,1007,1000,1001,1003,1009};
    if(i==KB_MODE){
        static char modes[256];
        snprintf(modes,sizeof(modes),"%s / %s",combat_mode_text(0),combat_mode_text(1));
        return modes;
    }
    if(i==KB_LAST)return tr("Dernier raccourci actif","Last active shortcut");
    if(i==KB_HUD)return tr("Afficher / masquer l’interface","Show / hide HUD");
    if(i==KB_PARTY_PREVIOUS)return tr("Membre précédent du groupe","Previous party member");
    if(i==KB_PARTY_NEXT)return tr("Membre suivant du groupe","Next party member");
    if(i==KB_SORT)return tr("Trier l’inventaire","Sort inventory");
    if(i==KB_COMBAT)return game_text(modern_intgame_text(1002));
    if(i>=KB_QUICK_SAVE) {
        const char* commands_fr[]={"Sauvegarde rapide","Chargement rapide","Barres compactes (interface classique)",
            "Capture d’écran","Options","Centrer sur le personnage","Viser la tête (maintenir)","Viser les bras (maintenir)",
            "Viser les jambes (maintenir)","Interface moderne / classique","Courir / marcher par défaut",
            "Forcer l’attaque (maintenir)"};
        const char* commands_en[]={"Quick save","Quick load","Compact bars (classic interface)",
            "Screenshot","Options","Center on character","Aim at head (hold)","Aim at arms (hold)",
            "Aim at legs (hold)","Modern / classic interface","Run / walk by default",
            "Force attack (hold)"};
        return tr(commands_fr[i-KB_QUICK_SAVE],commands_en[i-KB_QUICK_SAVE]);
    }
    if(i<8)return game_text(modern_intgame_text(labels[i]));
    if(i==KB_STEALTH || i==KB_STEAL)return game_text(sub_57A700(i==KB_STEALTH?0:1));
    const char* fr[]={"Fin du tour","Déplacement vers le haut","Déplacement à gauche","Déplacement vers le bas","Déplacement à droite"};
    const char* en[]={"End turn","Move up","Move left","Move down","Move right"};
    return tr(fr[i-KB_END],en[i-KB_END]);
}
static int key_chord(int key,int mods)
{
    return key|((mods&SDL_KMOD_SHIFT)?KEY_SHIFT:0);
}
/* A bare Shift can only be held for KB_FORCE_ATTACK. KEY_SHIFT marks chords. */
static bool key_is_shift(int key)
{
    return key==SDL_SCANCODE_LSHIFT || key==SDL_SCANCODE_RSHIFT;
}
static bool key_is(int i,int key,int mods)
{
    return !key_is_shift(key) && key_binding[i]!=0 && key_binding[i]==key_chord(key,mods);
}
static const char* key_name(int i)
{
    static char names[KB_COUNT][96];
    if(!key_binding[i])return tr("Aucune","None");
    const char* name;
    if(key_binding[i]&KEY_MOUSE) {
        int button=key_binding[i]&~(KEY_SHIFT|KEY_MOUSE);
        name=button==SDL_BUTTON_MIDDLE?tr("Clic molette","Middle click"):
            button==SDL_BUTTON_X1?tr("Souris 4","Mouse 4"):tr("Souris 5","Mouse 5");
    } else if(key_binding[i]==SDL_SCANCODE_LSHIFT)name=tr("Maj gauche","Left Shift");
    else if(key_binding[i]==SDL_SCANCODE_RSHIFT)name=tr("Maj droite","Right Shift");
    else if((key_binding[i]&~KEY_SHIFT)==SDL_SCANCODE_SPACE)name=tr("Espace","Space");
    else name=SDL_GetKeyName(SDL_GetKeyFromScancode(key_binding[i]&~KEY_SHIFT,SDL_KMOD_NONE,false));
    snprintf(names[i],sizeof(names[i]),"%s%s",(key_binding[i]&KEY_SHIFT)?tr("Maj + ","Shift + "):"",name);
    return names[i];
}
/* Translate canonical letter defaults to the current keyboard layout. */
static int key_default(int i)
{
    int binding=key_defaults[i],key=binding&~KEY_SHIFT;
    if(i>=KB_UP && i<=KB_RIGHT)return binding; // Physical WASD becomes ZQSD on AZERTY.
    if(key>=SDL_SCANCODE_A && key<=SDL_SCANCODE_Z)
        return SDL_GetScancodeFromKey('a'+key-SDL_SCANCODE_A,NULL)|(binding&KEY_SHIFT);
    return binding;
}
/* On some layouts a default is also a movement key or an earlier command, which keeps it. */
static void key_drop_repeated(int* bindings)
{
    for(int i=KB_SORT;i<KB_COUNT;i++)for(int j=0;j<i;j++)if(bindings[i]==bindings[j])bindings[i]=0;
}
static void key_reset_defaults(int* bindings)
{
    for(int i=0;i<KB_COUNT;i++)bindings[i]=key_default(i);
    key_drop_repeated(bindings);
}
static void key_save(void)
{
    FILE* f=fopen("modern-ui/keys.ini.tmp","w");if(!f)return;
    fprintf(f,"version=2\n");
    for(int i=0;i<KB_COUNT;i++)fprintf(f,"%d=%d\n",i,key_binding[i]);
    if(fclose(f)==0)SDL_RenamePath("modern-ui/keys.ini.tmp","modern-ui/keys.ini");
}
static bool key_allowed(int key)
{
    key&=~KEY_SHIFT;
    if(key&KEY_MOUSE)return key==(KEY_MOUSE|SDL_BUTTON_MIDDLE)
        || key==(KEY_MOUSE|SDL_BUTTON_X1) || key==(KEY_MOUSE|SDL_BUTTON_X2);
    /* AZERTY places M on the physical semicolon key. */
    SDL_Keycode letter=SDL_GetKeyFromScancode(key,SDL_KMOD_NONE,false);
    /* Numbers, modal controls, F1-F6 party orders and F11 belong to the engine. */
    if((key>=SDL_SCANCODE_F7 && key<=SDL_SCANCODE_F10) || key==SDL_SCANCODE_F12 || key==SDL_SCANCODE_TAB
        || key==SDL_SCANCODE_HOME || key==SDL_SCANCODE_END || key==SDL_SCANCODE_INSERT
        || key==SDL_SCANCODE_PAGEUP || key==SDL_SCANCODE_PAGEDOWN
        || key==SDL_SCANCODE_COMMA || key==SDL_SCANCODE_PERIOD || key==SDL_SCANCODE_SLASH)return true;
    return (letter>=SDLK_A && letter<=SDLK_Z) || (key>=SDL_SCANCODE_A && key<=SDL_SCANCODE_Z) || key==SDL_SCANCODE_SPACE
        || key==SDL_SCANCODE_LEFTBRACKET || key==SDL_SCANCODE_RIGHTBRACKET
        || key==SDL_SCANCODE_UP || key==SDL_SCANCODE_LEFT || key==SDL_SCANCODE_DOWN || key==SDL_SCANCODE_RIGHT;
}
static bool key_allowed_for(int i,int key)
{
    if(key_is_shift(key))return i==KB_FORCE_ATTACK;
    return key_allowed(key) && (!(key&KEY_MOUSE) || i==KB_SORT);
}
static void key_load(void)
{
    key_reset_defaults(key_binding);
    FILE* f=fopen("modern-ui/keys.ini","r");if(!f)return;
    int next[KB_COUNT];memcpy(next,key_binding,sizeof(next));int i,k,version=0;bool sort_loaded=false;int legacy_sort=1;
    bool loaded[KB_COUNT]={0};
    char line[128];
    while(fgets(line,sizeof(line),f)) {
        if(sscanf(line,"version=%d",&k)==1)version=k;
        else if(sscanf(line,"inventory_middle_sort=%d",&k)==1) {
            if(k==0 || k==1)legacy_sort=k;
        } else if(sscanf(line,"%d=%d",&i,&k)==2 && i>=0 && i<KB_COUNT && (!k || key_allowed_for(i,k))) {next[i]=k;loaded[i]=true;if(i==KB_SORT)sort_loaded=true;}
    }
    fclose(f);
    if(!sort_loaded && !legacy_sort)next[KB_SORT]=0;
    // Migrate only the complete old default profile; preserve custom bindings.
    bool legacy=version<2;
    for(i=0;i<KB_SORT;i++)if(!loaded[i] || next[i]!=key_legacy_defaults[i])legacy=false;
    if(next[KB_SORT])for(i=0;i<KB_COUNT;i++)
        if(i!=KB_SORT && next[KB_SORT]==key_default(i))legacy=false;
    if(legacy){int sort=next[KB_SORT];key_reset_defaults(next);next[KB_SORT]=sort;}
    for(int id=KB_LAST;id<KB_COUNT;id++)if(!loaded[id])
        for(i=0;i<id;i++)if(next[i]==next[id])next[id]=0;
    for(i=0;i<KB_COUNT;i++)for(int j=0;j<i;j++)if(next[i] && next[i]==next[j])return;
    memcpy(key_binding,next,sizeof(next));
    if(legacy)key_save();
}
static bool key_assign(int i,int key)
{
    if(i<0 || i>=KB_COUNT || (key && !key_allowed_for(i,key))) {
        SDL_strlcpy(key_status,tr("Touche réservée : utilisez une lettre, une flèche, Espace, Tab, F7-F10 ou F12.",
            "Reserved key: use a letter, arrow, Space, Tab, F7-F10 or F12."),sizeof(key_status));return false;
    }
    for(int j=0;j<KB_COUNT;j++)if(j!=i && key && key_binding[j]==key) {
        snprintf(key_status,sizeof(key_status),"%s : %s",tr("Déjà utilisée","Already used"),key_label(j));return false;
    }
    key_binding[i]=key;key_edit=-1;key_status[0]=0;key_save();return true;
}
static bool key_options_event(SDL_Event* event)
{
    /* Retain the release even if assignment ends or the menu changes. */
    if(event->type==SDL_EVENT_MOUSE_BUTTON_UP && event->button.button==key_mouse_capture) {
        key_mouse_capture=0;return true;
    }
    if(!native_menu() || mainmenu_ui_window_type_get()!=MM_WINDOW_OPTIONS || options_tab!=3 || key_edit<0)return false;
    if(event->type==SDL_EVENT_MOUSE_BUTTON_DOWN && key_edit==KB_SORT
        && (event->button.button==SDL_BUTTON_MIDDLE || event->button.button==SDL_BUTTON_X1 || event->button.button==SDL_BUTTON_X2)) {
        key_mouse_capture=event->button.button;
        int mods=SDL_GetModState();
        if(!(mods&(SDL_KMOD_CTRL|SDL_KMOD_ALT|SDL_KMOD_GUI)))
            key_assign(key_edit,key_chord(KEY_MOUSE|event->button.button,mods));
        return true;
    }
    if(event->type==SDL_EVENT_KEY_DOWN && !event->key.repeat) {
        if(event->key.scancode==SDL_SCANCODE_ESCAPE){key_edit=-1;key_status[0]=0;}
        else if(event->key.scancode==SDL_SCANCODE_BACKSPACE || event->key.scancode==SDL_SCANCODE_DELETE)key_assign(key_edit,0);
        else if(key_is_shift(event->key.scancode)) {
            /* Other commands wait for the key that completes a Shift chord. */
            if(key_edit==KB_FORCE_ATTACK && !(event->key.mod&(SDL_KMOD_CTRL|SDL_KMOD_ALT|SDL_KMOD_GUI)))
                key_assign(key_edit,event->key.scancode);
        } else if(!(event->key.mod&(SDL_KMOD_CTRL|SDL_KMOD_ALT|SDL_KMOD_GUI)))
            key_assign(key_edit,key_chord(event->key.scancode,event->key.mod));
    }
    return event->type==SDL_EVENT_KEY_DOWN || event->type==SDL_EVENT_KEY_UP || event->type==SDL_EVENT_TEXT_INPUT;
}
static void draw_key_options(float x,float y,float w)
{
    int pages=(KB_COUNT+KEY_ROWS_PER_PAGE-1)/KEY_ROWS_PER_PAGE;
    option_tab((SDL_FRect) { x, y + 143, w / 2 - 4, 38 }, 460, tr("Clavier / souris", "Keyboard / mouse"), !key_gamepad, true);
    option_tab((SDL_FRect) { x + w / 2 + 4, y + 143, w / 2 - 4, 38 }, 461, tr("Manette", "Gamepad"), key_gamepad, true);
    if(key_gamepad){draw_pad_options(x,y,w);return;}
    for(int row=0;row<KEY_ROWS_PER_PAGE;row++){
        int index=key_page*KEY_ROWS_PER_PAGE+row;
        if(index>=KB_COUNT)break;
        int i=key_display_order[index];
        float yy=y+190+row*40;
        option_row(x,yy,w,key_label(i),true);
        option_button((SDL_FRect){x+option_label_width(w),yy+2,228,36},key_action(i),
            key_edit==i?tr("Appuyez sur une touche","Press a key"):key_name(i),key_edit==i,true);
    }
    const char* hint=key_edit>=0?tr("Échap annule. Retour arrière efface le raccourci.","Escape cancels. Backspace clears the binding."):
        tr("Sélectionnez une touche pour modifier son affectation.","Select a key to change its binding.");
    button_label(1,*key_status?key_status:hint,(SDL_FRect){x,y+590,w,40},false,*key_status?GOLD:MUTED);
    char page[24];snprintf(page,sizeof(page),"%d / %d",key_page+1,pages);
    button((SDL_FRect){x,y+648,36,36},419,"<",-1,false,key_page>0);
    button_label(1,page,(SDL_FRect){x+40,y+645,66,42},true,GOLD);
    button((SDL_FRect){x+110,y+648,36,36},420,">",-1,false,key_page+1<pages);
    float cx=x+option_label_width(w),bw=(fminf(400,w-option_label_width(w))-12)/3;
    option_button((SDL_FRect){cx,y+648,bw,36},422,"AZERTY",false,true);
    option_button((SDL_FRect){cx+bw+6,y+648,bw,36},423,"QWERTY",false,true);
    option_button((SDL_FRect){cx+2*(bw+6),y+648,bw,36},424,tr("Par défaut","Defaults"),false,true);
}
static bool key_options_action(int action)
{
    if(action==418){options_tab=3;key_edit=-1;key_status[0]=0;return true;}
    if(options_tab!=3)return false;
    if(action==460 || action==461){key_gamepad=action==461;key_edit=-1;return true;}
    if(key_gamepad && pad_options_action(action))return true;
    if(key_row_action(action)){key_edit=action-KEY_ACTION;key_status[0]=0;return true;}
    if(action==419 || action==420){
        int next=key_page+(action==419?-1:1);
        if(next>=0 && next*KEY_ROWS_PER_PAGE<KB_COUNT)key_page=next;
        key_edit=-1;return true;
    }
    if(action>=422 && action<=424){
        int sort=key_binding[KB_SORT];
        key_reset_defaults(key_binding);
        if(action!=424){
            key_binding[KB_SORT]=sort;
            const char* keys=action==422?"zqsd":"wasd";
            for(int j=0;j<4;j++)key_binding[KB_UP+j]=SDL_GetScancodeFromKey(keys[j],NULL);
            /* BÉPO places Z and W on the physical bracket keys. */
            key_drop_repeated(key_binding);
        }
        key_edit=-1;key_status[0]=0;key_save();return true;
    }
    return false;
}
static int key_for_action(int action)
{
    switch(action){case 2:case 1104:return KB_INVENTORY;case 0:return KB_JOURNAL;
    case 1:case 1105:return KB_CHARACTER;case 3:return KB_MAP;case 6:return KB_SPELLS;
    case 7:case 1103:return KB_COMBAT;case 5:return KB_SKILLS;case 8:return KB_SCHEMATICS;case 9:return KB_REST;
    case 952:return KB_LAST;case 731:return KB_SORT;case 951:return KB_STEALTH;case 950:return KB_STEAL;case 1100:return KB_END;case 1112:return KB_MODE;default:return -1;}
}

/* Extra Shift is ignored unless that combination has its own action, as with
 * the original keys. Returns -1 when no command uses this key. */
static int key_command_find(int key,int mods)
{
    if(key_is_shift(key))return -1;
    for(int i=KB_QUICK_SAVE;i<KB_COUNT;i++)if(key_is(i,key,mods))return i;
    if(!(mods&SDL_KMOD_SHIFT))return -1;
    for(int i=0;i<KB_QUICK_SAVE;i++)if(key_is(i,key,mods))return -1;
    for(int i=KB_QUICK_SAVE;i<KB_COUNT;i++)if(key_binding[i] && key_binding[i]==key)return i;
    return -1;
}
static bool key_types_text(int key)
{
    return key<SDL_SCANCODE_F1 || key>SDL_SCANCODE_F12;
}
/* Deliver a command's assigned key as the key the engine expects. Called only
 * for keys that no modern screen has consumed. Returns true to consume. */
static int key_command_held[SDL_SCANCODE_COUNT];
static void key_command_deliver(SDL_Event* event,int scancode)
{
    event->key.scancode=scancode;
    event->key.key=SDL_GetKeyFromScancode(scancode,SDL_KMOD_NONE,false);
}
static void key_toggle_run(void)
{
    bool run=tig_net_is_active()?get_always_run(player_get_local_pc_obj()):settings_get_value(&settings,ALWAYS_RUN_KEY)!=0;
    set_always_run(!run);
    const char* text=!run?tr("Course par défaut. Maintenez Ctrl pour marcher.","Running by default. Hold Ctrl to walk."):
        (SDL_GetModState()&SDL_KMOD_NUM)?tr("Marche par défaut, mais Verr. Num fait encore courir.","Walking by default, but Num Lock still makes characters run."):
        tr("Marche par défaut. Maintenez Ctrl pour courir.","Walking by default. Hold Ctrl to run.");
    char encoded[256];
    to_game(text,encoded,sizeof(encoded));
    UiMessage message={.type=UI_MSG_TYPE_FEEDBACK,.str=encoded};
    intgame_message_window_display_msg(&message);
}
static bool key_command_event(SDL_Event* event)
{
    int key=event->key.scancode;
    if(key<=SDL_SCANCODE_UNKNOWN || key>=SDL_SCANCODE_COUNT)return false;
    int target=key_command_held[key];
    if(event->type==SDL_EVENT_KEY_UP) {
        /* Finish what the press started, even if Shift or the bindings changed. */
        key_command_held[key]=0;
        if(!target)return false;
        if(target<0 || journal || native_panel())return true;
        key_command_deliver(event,target);
        return false;
    }
    key_command_held[key]=0;
    if(key_types_text(key) && SDL_TextInputActive(window))return false;
    bool menu=mainmenu_ui_is_active();
    int command=key_command_find(key,event->key.mod);
    if(menu && command!=KB_OPTIONS)command=-1;
    if(command==KB_RUN) {
        if(!event->key.repeat)key_toggle_run();
        key_command_held[key]=-1;
        return true;
    }
    if(command==KB_FORCE_ATTACK) { /* Read from the keyboard state while held. */
        key_command_held[key]=-1;
        return true;
    }
    if(command>=0 && command!=KB_INTERFACE) {
        key_command_held[key]=key_defaults[command];
        key_command_deliver(event,key_defaults[command]);
        return false;
    }
    /* An original key without its command must not trigger the engine shortcut. */
    for(int i=KB_QUICK_SAVE;i<KB_INTERFACE;i++)
        if(key==key_defaults[i] && (!menu || i==KB_OPTIONS)) {
            key_command_held[key]=-1;
            return true;
        }
    return false;
}
/* Screenshots work over every screen, including menus and dialogs, so this
 * runs before anything else can use the key. */
static bool key_screenshot_event(const SDL_Event* event)
{
    if(event->type!=SDL_EVENT_KEY_DOWN || event->key.repeat || key_edit>=0
        || key_command_find(event->key.scancode,event->key.mod)!=KB_SCREENSHOT
        || (key_types_text(event->key.scancode) && SDL_TextInputActive(window)))return false;
    tig_video_screenshot_make();
    return true;
}
/* Held aiming key: 0 head, 1 arms, 2 legs. */
bool modern_aim_key(int location)
{
    int binding=key_binding[KB_AIM_HEAD+location],mods=SDL_GetModState();
    if(!binding || SDL_TextInputActive(window))return false;
    int key=binding&~KEY_SHIFT;
    return key_command_find(key,mods)==KB_AIM_HEAD+location && SDL_GetKeyboardState(NULL)[key];
}
/* Held key that attacks instead of talking. A bare Shift is not a command key. */
static bool pad_force_attack; /* The controller chose Attack for this order. */
bool modern_force_attack_key(void)
{
    if(pad_force_attack)return true;
    int binding=key_binding[KB_FORCE_ATTACK],key=binding&~KEY_SHIFT;
    if(!binding || SDL_TextInputActive(window))return false;
    return (key_is_shift(key) || key_command_find(key,SDL_GetModState())==KB_FORCE_ATTACK) && SDL_GetKeyboardState(NULL)[key];
}
