// berth's own frame on Wayland, in the copy of Blood's `ui` that tools/blood-local.sh makes. `ui` 0.0.30 always asks
// the desktop for a title bar, and has no way to move, resize, maximize or minimize a window. Here the desktop is
// asked for none, the window's edges resize it, and berth asks for the rest (src/frame.c, src/frame.blood).
// ui-frame.patch calls these functions from wayland_linux.c, which includes this file. Once `ui` can do it
// (https://github.com/anomalyco/blood/issues/1901, 10828 and 10829), both go.

// What berth is told, and what it can ask for: the same numbers are in src/frame.blood.
enum { BERTH_OWN = 1u, BERTH_MAXIMIZED = 2u, BERTH_FIXED = 4u };
enum { BERTH_LOOK = 0u, BERTH_MOVE = 1u, BERTH_ZOOM = 2u, BERTH_MINIMIZE = 3u, BERTH_MENU = 4u,
       BERTH_LARGE = 5u };

// How near to an edge the pointer resizes, and how near to a corner it does so both ways, in points.
#define BERTH_EDGE 6.0
#define BERTH_CORNER 16.0
// So far the pointer goes before a press on the bar moves the window: less is a click, or half of a double one.
#define BERTH_SLACK 3.0

// berth has one window, and all of this happens on its thread.
static struct {
    LinuxShell *s;
    uint32_t state;
    uint32_t serial;    // of the last press: the desktop moves a window only for a press that it knows
    double   x, y;      // where that was
    uint32_t edge;      // the one under the pointer
    bool     held;      // that edge was pressed, and `ui` does not know it
    bool     moves;     // the bar was pressed, and the window goes with the pointer
    int32_t  w, h;      // the size when it is not maximized, and the one when it is: as the desktop counts
    int32_t  full_w, full_h;
} berth_f;

// The next window opens maximized.
static bool berth_large;

static void berth_open(LinuxShell *s) {
    if (s->is_panel) return;
    memset(&berth_f, 0, sizeof berth_f);
    berth_f.s = s;
    berth_f.state = BERTH_OWN;
    berth_f.w = (int32_t)((double)s->w_pt * (double)ui_scale_of(s));
    berth_f.h = (int32_t)((double)s->h_pt * (double)ui_scale_of(s));
    // Asked for this early, it is never seen in its other size.
    if (berth_large) {
        berth_f.state |= BERTH_MAXIMIZED;
        xdg_toplevel_set_maximized(s->xdg_top);
    }
    berth_large = false;
}

static void berth_gone(LinuxShell *s) {
    if (berth_f.s == s) memset(&berth_f, 0, sizeof berth_f);
}

static void berth_becomes(uint32_t state) {
    if (berth_f.state == state) return;
    berth_f.state = state;
    // Its size may stay the same, and its buttons and corners do not.
    ui_linux_request_repaint(berth_f.s);
}

// The desktop has the last word: a rule for windows may give this one a title bar all the same.
static void berth_deco(LinuxShell *s, uint32_t mode) {
    if (berth_f.s != s) return;
    bool own = mode != ZXDG_TOPLEVEL_DECORATION_V1_MODE_SERVER_SIDE;
    berth_becomes(own ? berth_f.state | BERTH_OWN : berth_f.state & ~BERTH_OWN);
}

// The size to go back to. The desktop knows none for a window that opened maximized, and one as large as the screen
// would look as if nothing had happened.
static void berth_sizes(LinuxShell *s, uint32_t now) {
    if (now & BERTH_FIXED) return;
    if (now & BERTH_MAXIMIZED) {
        berth_f.full_w = s->pending_w;
        berth_f.full_h = s->pending_h;
        return;
    }
    if (berth_f.state & BERTH_MAXIMIZED) {
        int32_t fw = berth_f.full_w, fh = berth_f.full_h;
        if (s->pending_w <= 0 || s->pending_h <= 0) {
            s->pending_w = berth_f.w;
            s->pending_h = berth_f.h;
        }
        if (fw > 0 && fh > 0 && s->pending_w >= fw && s->pending_h >= fh) {
            s->pending_w = fw * 4 / 5;
            s->pending_h = fh * 4 / 5;
        }
    }
    if (s->pending_w > 0 && s->pending_h > 0) {
        berth_f.w = s->pending_w;
        berth_f.h = s->pending_h;
    }
}

static void berth_states(LinuxShell *s, struct wl_array *states) {
    if (berth_f.s != s) return;
    uint32_t now = berth_f.state & BERTH_OWN;
    const uint32_t *st;
    wl_array_for_each(st, states) {
        switch (*st) {
            case XDG_TOPLEVEL_STATE_MAXIMIZED: now |= BERTH_MAXIMIZED; break;
            case XDG_TOPLEVEL_STATE_FULLSCREEN:
            case XDG_TOPLEVEL_STATE_TILED_LEFT:
            case XDG_TOPLEVEL_STATE_TILED_RIGHT:
            case XDG_TOPLEVEL_STATE_TILED_TOP:
            case XDG_TOPLEVEL_STATE_TILED_BOTTOM: now |= BERTH_FIXED; break;
            default: break;
        }
    }
    berth_sizes(s, now);
    berth_becomes(now);
}

static uint32_t berth_edge_at(const LinuxShell *s) {
    if (berth_f.state != BERTH_OWN) return XDG_TOPLEVEL_RESIZE_EDGE_NONE;
    double x = s->ptr_x, y = s->ptr_y, w = (double)s->w_pt, h = (double)s->h_pt;
    if (x < 0.0 || y < 0.0 || x > w || y > h) return XDG_TOPLEVEL_RESIZE_EDGE_NONE;
    bool on_x = x < BERTH_EDGE || x >= w - BERTH_EDGE, on_y = y < BERTH_EDGE || y >= h - BERTH_EDGE;
    if (!on_x && !on_y) return XDG_TOPLEVEL_RESIZE_EDGE_NONE;
    // Along an edge, the last bit before a corner is the corner's.
    double near_x = on_y ? BERTH_CORNER : BERTH_EDGE, near_y = on_x ? BERTH_CORNER : BERTH_EDGE;
    uint32_t edge = XDG_TOPLEVEL_RESIZE_EDGE_NONE;
    if (y < near_y) edge |= XDG_TOPLEVEL_RESIZE_EDGE_TOP;
    else if (y >= h - near_y) edge |= XDG_TOPLEVEL_RESIZE_EDGE_BOTTOM;
    if (x < near_x) edge |= XDG_TOPLEVEL_RESIZE_EDGE_LEFT;
    else if (x >= w - near_x) edge |= XDG_TOPLEVEL_RESIZE_EDGE_RIGHT;
    return edge;
}

static void berth_pointer_on(LinuxShell *s, uint32_t edge) {
    if (berth_f.edge == edge) return;
    berth_f.edge = edge;
    if (edge == XDG_TOPLEVEL_RESIZE_EDGE_NONE) {
        (void)apply_cursor(s, s->cur_kind);
        return;
    }
    // This makes the device, where there is none yet.
    if (!s->cur_mgr || !apply_cursor(s, UI_CURSOR_DEFAULT) || !s->cur_dev) return;
    static const uint32_t shapes[] = {
        [XDG_TOPLEVEL_RESIZE_EDGE_TOP]          = WP_CURSOR_SHAPE_DEVICE_V1_SHAPE_N_RESIZE,
        [XDG_TOPLEVEL_RESIZE_EDGE_BOTTOM]       = WP_CURSOR_SHAPE_DEVICE_V1_SHAPE_S_RESIZE,
        [XDG_TOPLEVEL_RESIZE_EDGE_LEFT]         = WP_CURSOR_SHAPE_DEVICE_V1_SHAPE_W_RESIZE,
        [XDG_TOPLEVEL_RESIZE_EDGE_RIGHT]        = WP_CURSOR_SHAPE_DEVICE_V1_SHAPE_E_RESIZE,
        [XDG_TOPLEVEL_RESIZE_EDGE_TOP_LEFT]     = WP_CURSOR_SHAPE_DEVICE_V1_SHAPE_NW_RESIZE,
        [XDG_TOPLEVEL_RESIZE_EDGE_TOP_RIGHT]    = WP_CURSOR_SHAPE_DEVICE_V1_SHAPE_NE_RESIZE,
        [XDG_TOPLEVEL_RESIZE_EDGE_BOTTOM_LEFT]  = WP_CURSOR_SHAPE_DEVICE_V1_SHAPE_SW_RESIZE,
        [XDG_TOPLEVEL_RESIZE_EDGE_BOTTOM_RIGHT] = WP_CURSOR_SHAPE_DEVICE_V1_SHAPE_SE_RESIZE,
    };
    wp_cursor_shape_device_v1_set_shape(s->cur_dev, s->ptr_serial, shapes[edge]);
}

// From here on the desktop has the pointer, and keeps the button's release to itself.
static void berth_let_go(LinuxShell *s) {
    for (uint32_t btn = 0u; btn < 3u; btn++) {
        if (!(s->ptr_buttons & (1u << btn))) continue;
        s->ptr_buttons &= (uint8_t)~(1u << btn);
        push_point(s, EV_UP, xkb_mods(s->xkb_st) | (btn << UI_BUTTON_SHIFT), s->ptr_x, s->ptr_y);
    }
}

// The pointer has just come in: the desktop wants to hear its shape anew.
static void berth_enter(LinuxShell *s) {
    if (berth_f.s != s) return;
    berth_f.edge = XDG_TOPLEVEL_RESIZE_EDGE_NONE;
    berth_f.held = berth_f.moves = false;
    berth_pointer_on(s, berth_edge_at(s));
}

// The pointer has moved, and `ui` is told of it after this.
static void berth_motion(LinuxShell *s) {
    if (berth_f.s != s || !s->xdg_top) return;
    if (berth_f.moves) {
        double x = s->ptr_x - berth_f.x, y = s->ptr_y - berth_f.y;
        if (x * x + y * y < BERTH_SLACK * BERTH_SLACK) return;
        berth_f.moves = false;
        berth_let_go(s);
        xdg_toplevel_move(s->xdg_top, s->wl_seat, berth_f.serial);
        (void)wl_display_flush(s->wl_dpy);
        return;
    }
    // What is being dragged does not become an edge on its way.
    if (s->ptr_buttons == 0u && !berth_f.held) berth_pointer_on(s, berth_edge_at(s));
}

// Whether the press or release was the frame's, so that `ui` must not hear of it.
static bool berth_button(LinuxShell *s, uint32_t ser, uint32_t button, bool pressed) {
    if (berth_f.s != s || !s->xdg_top) return false;
    if (!pressed) {
        berth_f.moves = false;
        bool ours = berth_f.held && button == 0x110u;
        if (ours) berth_f.held = false;
        return ours;
    }
    berth_f.serial = ser;
    berth_f.x = s->ptr_x;
    berth_f.y = s->ptr_y;
    if (button != 0x110u || s->ptr_buttons != 0u) return false;
    uint32_t edge = berth_edge_at(s);
    if (edge == XDG_TOPLEVEL_RESIZE_EDGE_NONE) return false;
    berth_f.held = true;
    xdg_toplevel_resize(s->xdg_top, s->wl_seat, ser, edge);
    (void)wl_display_flush(s->wl_dpy);
    return true;
}

// What src/frame.c calls. It says how the window is.
uint32_t blood_ui_berth_frame(uint32_t what);
uint32_t blood_ui_berth_frame(uint32_t what) {
    LinuxShell *s = berth_f.s;
    if (what == BERTH_LARGE) berth_large = true;
    if (!s || !s->xdg_top) {
        // The first picture is drawn before anything is known. Where there is Wayland, the frame will be ours.
        const char *wl = getenv("WAYLAND_DISPLAY");
        return !s && wl && wl[0] ? BERTH_OWN | (berth_large ? BERTH_MAXIMIZED : 0u) : 0u;
    }
    switch (what) {
        case BERTH_MOVE:
            berth_f.moves = (s->ptr_buttons & 1u) != 0u && !(berth_f.state & BERTH_FIXED);
            break;
        case BERTH_ZOOM:
            berth_f.moves = false;
            if (berth_f.state & BERTH_MAXIMIZED) xdg_toplevel_unset_maximized(s->xdg_top);
            else xdg_toplevel_set_maximized(s->xdg_top);
            break;
        case BERTH_MINIMIZE:
            xdg_toplevel_set_minimized(s->xdg_top);
            break;
        case BERTH_MENU: {
            double us = (double)ui_scale_of(s);
            berth_let_go(s);
            xdg_toplevel_show_window_menu(
                s->xdg_top, s->wl_seat, berth_f.serial, (int32_t)(berth_f.x * us), (int32_t)(berth_f.y * us));
            break;
        }
        default: break;
    }
    if (what != BERTH_LOOK) (void)wl_display_flush(s->wl_dpy);
    return berth_f.state;
}
