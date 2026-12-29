/* Controller input becomes the key presses the launcher already handles. The
 * device, its barrier for held buttons and its settings are shared with the game. */
#include "ui/modern_gamepad.h"

enum { PAD_SETTLE_MS = 300, PAD_DELAY_MS = 400, PAD_REPEAT_MS = 110 };
static ModernPadState pad;
static bool pad_used; // Outline fields that only show a caret once a controller moves the focus.

static int pad_setting(const char* ini, const char* name, int value)
{
    const char* field = ini ? strstr(ini, name) : NULL;
    if (field) sscanf(field + strlen(name), "%d", &value);
    return value;
}

static void pad_start(void)
{
    char* ini = SDL_LoadFile("modern-ui/gamepad.ini", NULL);
    if (pad_setting(ini, "Enabled=", 1)) {
        modern_pad_init(&pad);
        pad.deadzone = pad_setting(ini, "Deadzone=", pad.deadzone);
        int swap = pad_setting(ini, "SwapConfirm=", -1);
        if (swap >= 0) {
            pad.swap_confirm_override = true;
            pad.swap_confirm = swap != 0;
        }
    }
    SDL_free(ini);
}

static bool pad_key(SDL_Keycode key, SDL_Keymod mod, bool repeat)
{
    SDL_Event event = { .key = { .type = SDL_EVENT_KEY_DOWN, .key = key, .mod = mod, .repeat = repeat } };
    pad_used = true;
    return SDL_PushEvent(&event);
}

/* Returns the held navigation key. Shift+Tab is reported as a negative Tab. */
static int pad_direction(bool moving)
{
    const Uint32 buttons = pad.held | pad.pressed;
    const float limit = moving ? .35f : .5f;
    // An ambiguous diagonal cancels itself instead of alternating.
    const float step = pad.left.x + pad.left.y;
    if (buttons & (PAD_BUTTON(SDL_GAMEPAD_BUTTON_DPAD_UP) | PAD_BUTTON(SDL_GAMEPAD_BUTTON_DPAD_LEFT))) return -(int)SDLK_TAB;
    if (buttons & (PAD_BUTTON(SDL_GAMEPAD_BUTTON_DPAD_DOWN) | PAD_BUTTON(SDL_GAMEPAD_BUTTON_DPAD_RIGHT))) return SDLK_TAB;
    if (buttons & PAD_BUTTON(SDL_GAMEPAD_BUTTON_LEFT_SHOULDER)) return SDLK_PAGEUP;
    if (buttons & PAD_BUTTON(SDL_GAMEPAD_BUTTON_RIGHT_SHOULDER)) return SDLK_PAGEDOWN;
    if (SDL_fabsf(step) > limit) return step < 0 ? -(int)SDLK_TAB : (int)SDLK_TAB;
    if (SDL_fabsf(pad.right.y) > limit) return pad.right.y < 0 ? SDLK_UP : SDLK_DOWN;
    return 0;
}

/* Queue this frame's key presses. Returns false when there are none. */
static bool pad_keys(bool focused, Uint64 now)
{
    static SDL_JoystickID known;
    static Uint64 settled, next;
    static int moving;
    static bool was_focused;
    modern_pad_sample(&pad, focused);
    if (pad.id != known || focused != was_focused) {
        known = pad.id;
        was_focused = focused;
        settled = now + PAD_SETTLE_MS;
    }
    // A button held while the launcher opens, returns to the front or finds the
    // controller can be reported late. It must be released before it counts.
    if (!pad.device || now < settled) {
        modern_pad_barrier(&pad);
        moving = 0;
        return false;
    }
    bool sent = false;
    const int direction = pad_direction(moving != 0);
    const bool fresh = direction != moving;
    if (direction && (fresh || now >= next)) {
        sent = pad_key(SDL_abs(direction), direction < 0 ? SDL_KMOD_SHIFT : SDL_KMOD_NONE, !fresh);
        next = now + (fresh ? PAD_DELAY_MS : PAD_REPEAT_MS);
    }
    moving = direction;
    // Space confirms like Enter everywhere, but adds nothing to a text field.
    if (pad.pressed & PAD_BUTTON(modern_pad_confirm(&pad))) sent |= pad_key(SDLK_SPACE, SDL_KMOD_NONE, false);
    if (pad.pressed & PAD_BUTTON(modern_pad_back(&pad))) sent |= pad_key(SDLK_ESCAPE, SDL_KMOD_NONE, false);
    modern_pad_clear_edges(&pad);
    return sent;
}

/* Test device: one script character per frame, held until '-' releases everything. */
static bool probe_pad(char step)
{
    static SDL_JoystickID id;
    static const char buttons[] = "ab" "udlr" "[]";
    static const SDL_GamepadButton codes[] = {
        SDL_GAMEPAD_BUTTON_SOUTH, SDL_GAMEPAD_BUTTON_EAST,
        SDL_GAMEPAD_BUTTON_DPAD_UP, SDL_GAMEPAD_BUTTON_DPAD_DOWN,
        SDL_GAMEPAD_BUTTON_DPAD_LEFT, SDL_GAMEPAD_BUTTON_DPAD_RIGHT,
        SDL_GAMEPAD_BUTTON_LEFT_SHOULDER, SDL_GAMEPAD_BUTTON_RIGHT_SHOULDER,
    };
    if (step == '.') return true;
    if (step == 'c') {
        // Present even when the settings keep the launcher from using it.
        if (!SDL_InitSubSystem(SDL_INIT_GAMEPAD)) return false;
        SDL_VirtualJoystickDesc desc;
        SDL_INIT_INTERFACE(&desc);
        desc.vendor_id = 0x1209;
        desc.product_id = 0xa11c;
        desc.type = SDL_JOYSTICK_TYPE_GAMEPAD;
        desc.naxes = SDL_GAMEPAD_AXIS_COUNT;
        desc.nbuttons = SDL_GAMEPAD_BUTTON_COUNT;
        desc.axis_mask = (1u << SDL_GAMEPAD_AXIS_COUNT) - 1;
        desc.button_mask = (1u << SDL_GAMEPAD_BUTTON_COUNT) - 1;
        desc.name = "Renaissance launcher regression";
        id = SDL_AttachVirtualJoystick(&desc);
        return id && SDL_OpenJoystick(id);
    }
    if (step == 'x') return SDL_DetachVirtualJoystick(id);
    SDL_Joystick* device = SDL_GetJoystickFromID(id);
    if (!device) return false;
    if (step == '-') {
        for (size_t i = 0; i < SDL_arraysize(codes); ++i) SDL_SetJoystickVirtualButton(device, codes[i], false);
        for (int i = 0; i < SDL_GAMEPAD_AXIS_LEFT_TRIGGER; ++i) SDL_SetJoystickVirtualAxis(device, i, 0);
        return true;
    }
    switch (step) {
    case '<': return SDL_SetJoystickVirtualAxis(device, SDL_GAMEPAD_AXIS_LEFTX, -32768);
    case '>': return SDL_SetJoystickVirtualAxis(device, SDL_GAMEPAD_AXIS_LEFTX, 32767);
    case '^': return SDL_SetJoystickVirtualAxis(device, SDL_GAMEPAD_AXIS_RIGHTY, -32768);
    case 'v': return SDL_SetJoystickVirtualAxis(device, SDL_GAMEPAD_AXIS_RIGHTY, 32767);
    }
    const char* button = strchr(buttons, step);
    return button && SDL_SetJoystickVirtualButton(device, codes[button - buttons], true);
}
