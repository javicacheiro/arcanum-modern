/* Options > Saves: how many saves each rotation keeps, and what they cost. */
static ModernSaveUsage saves_usage;

static void saves_help(float x, float y, float w, const char* text)
{
    button_label(0, text, (SDL_FRect) { x, y + 46, w, 24 }, false, MUTED);
}

static void saves_toggle(float x, float row, float w, const char* label, const char* key, int action)
{
    bool on = settings_get_value(&settings, key) != 0;
    MesFileEntry entry = { .num = on ? 1 : 0 };
    const char* state = on ? tr("Oui", "Yes") : tr("Non", "No");
    if (option_boolean_file != MES_FILE_HANDLE_INVALID && mes_search(option_boolean_file, &entry)) state = game_text(entry.str);
    option_row(x, row, w, label, true);
    option_button((SDL_FRect) { x + option_label_width(w), row + 3, 206, 36 }, action, state, false, true);
}

static void draw_saves_options(float x, float y, float w)
{
    const float pitch = 80;
    float row = y + 193;
    char value[64];
    int quick = modern_saves_kept(MODERN_QUICK_SAVES_KEY);
    int periodic = modern_saves_kept(MODERN_PERIODIC_SAVES_KEY);
    int minutes = modern_periodic_minutes();
    SDL_FRect control = { x + option_label_width(w), row + 3, 206, 36 };

    option_section(x, y + 151, w, tr("Sauvegardes", "Saves"));

    snprintf(value, sizeof(value), "%d", quick);
    option_choice(x, row, w, tr("Rapides conservées", "Quick saves kept"), value,
        QUICK_SAVES_ACTION, QUICK_SAVES_ACTION + 1,
        quick > MODERN_SAVES_KEPT_MIN, quick < MODERN_SAVES_KEPT_MAX, true);
    saves_help(x, row, w, tr("Chaque sauvegarde rapide est distincte ; la plus ancienne est supprimée au-delà de ce nombre.",
        "Each quick save is separate; beyond this number the oldest is deleted."));
    row += pitch;

    if (minutes) snprintf(value, sizeof(value), tr("Toutes les %d min", "Every %d min"), minutes);
    else snprintf(value, sizeof(value), "%s", tr("Désactivé", "Off"));
    option_choice(x, row, w, tr("Sauvegarde périodique", "Periodic save"), value,
        PERIODIC_MINUTES_ACTION, PERIODIC_MINUTES_ACTION + 1,
        modern_periodic_minutes_step(minutes, -1) != minutes,
        modern_periodic_minutes_step(minutes, 1) != minutes, true);
    saves_help(x, row, w, tr("Temps de jeu effectif. Attend la fin des combats et des dialogues.",
        "Counts time played. Waits until combat and dialogue are over."));
    row += pitch;

    snprintf(value, sizeof(value), "%d", periodic);
    option_choice(x, row, w, tr("Périodiques conservées", "Periodic saves kept"), value,
        PERIODIC_SAVES_ACTION, PERIODIC_SAVES_ACTION + 1,
        minutes && periodic > MODERN_SAVES_KEPT_MIN, minutes && periodic < MODERN_SAVES_KEPT_MAX, minutes != 0);
    if (minutes) {
        char help[160];
        snprintf(help, sizeof(help), tr("Permet de revenir environ %d minutes en arrière.",
            "Lets you go back about %d minutes."), minutes * periodic);
        saves_help(x, row, w, help);
    }
    row += pitch;

    saves_toggle(x, row, w, tr("Sauvegardes automatiques", "Automatic saves"), MODERN_AUTOSAVE_KEY, 447);
    saves_help(x, row, w, tr("Avant et après les combats, et avant les changements de zone.",
        "Before and after combat, and before changing areas."));
    row += pitch;

    saves_toggle(x, row, w, tr("Sauvegardes d’arrivée", "Arrival saves"), MODERN_ARRIVAL_SAVES_KEY, ARRIVAL_SAVES_ACTION);
    saves_help(x, row, w, tr("Dans chaque lieu, garde votre premier et votre dernier passage.",
        "Keeps your first and latest arrival in each place."));
    row += pitch;

    option_row(x, row, w, tr("Dossier des sauvegardes", "Save directory"), true);
    control.y = row + 3;
    option_button(control, 448, tr("Modifier…", "Change…"), false, !tig_net_is_active());
    button_label(0, *modern_save_directory_get() ? tr("Personnalisé", "Custom") : tr("Dossier du jeu", "Game folder"),
        (SDL_FRect) { control.x + control.w + 17, row, x + w - control.x - control.w - 17, 42 }, false, MUTED);

    const double megabyte = 1024.0 * 1024.0;
    char usage[200];
    snprintf(usage, sizeof(usage), tr("%u sauvegardes : %.1f Mo au total ; la plus grande fait %.1f Mo.",
        "%u saves: %.1f MB in total; the largest is %.1f MB."),
        saves_usage.saves, saves_usage.bytes / megabyte, saves_usage.largest / megabyte);
    saves_help(x, row, w, usage);
}

static bool saves_options_action(int action)
{
    if (action == SAVES_TAB_ACTION) {
        if (!modern_graphics.deadline) {
            options_tab = OPTIONS_SAVES_TAB;
            key_edit = -1;
            modern_save_usage(&saves_usage);
        }
        return true;
    }
    if (options_tab != OPTIONS_SAVES_TAB) return false;

    int step = action & 1 ? 1 : -1;
    switch (action) {
    case 447:
        settings_set_value(&settings, MODERN_AUTOSAVE_KEY, !settings_get_value(&settings, MODERN_AUTOSAVE_KEY));
        break;
    case ARRIVAL_SAVES_ACTION:
        settings_set_value(&settings, MODERN_ARRIVAL_SAVES_KEY, !settings_get_value(&settings, MODERN_ARRIVAL_SAVES_KEY));
        break;
    case QUICK_SAVES_ACTION:
    case QUICK_SAVES_ACTION + 1:
    case PERIODIC_SAVES_ACTION:
    case PERIODIC_SAVES_ACTION + 1: {
        const char* key = action < PERIODIC_SAVES_ACTION ? MODERN_QUICK_SAVES_KEY : MODERN_PERIODIC_SAVES_KEY;
        settings_set_value(&settings, key,
            SDL_clamp(modern_saves_kept(key) + step, MODERN_SAVES_KEPT_MIN, MODERN_SAVES_KEPT_MAX));
        break;
    }
    case PERIODIC_MINUTES_ACTION:
    case PERIODIC_MINUTES_ACTION + 1:
        settings_set_value(&settings, MODERN_PERIODIC_MINUTES_KEY,
            modern_periodic_minutes_step(modern_periodic_minutes(), step));
        break;
    default:
        return false;
    }
    settings_save(&settings);
    return true;
}
