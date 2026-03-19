#!/bin/bash
# Launch YakuDash as a Kitty session with splits
# Kitty handles all the terminal rendering beautifully

DASH_DIR="$HOME/yaku-dash"

kitty \
    --title "YakuDash" \
    --class "yakudash" \
    -o "font_size=13" \
    -o "font_family=JetBrains Mono" \
    -o "bold_font=auto" \
    -o "background=#080a0c" \
    -o "foreground=#c8d0d8" \
    -o "cursor_color=#2dcc70" \
    -o "selection_background=#1a4030" \
    -o "active_border_color=#2dcc70" \
    -o "inactive_border_color=#1e2830" \
    -o "tab_bar_background=#0e1214" \
    -o "active_tab_background=#1a4030" \
    -o "active_tab_foreground=#2dcc70" \
    -o "inactive_tab_background=#151a1e" \
    -o "inactive_tab_foreground=#4a5560" \
    -o "window_padding_width=6" \
    -o "hide_window_decorations=yes" \
    -o "confirm_os_window_close=0" \
    -o "enabled_layouts=tall:bias=70,stack" \
    -o "tab_bar_style=powerline" \
    -o "tab_title_template= {title} " \
    --session "$DASH_DIR/kitty-session.conf"
