#!/bin/bash
# YakuDash toggle — auto-detects primary monitor size
MON=$(xrandr | grep " connected primary" | grep -oP '\d+x\d+\+\d+\+\d+')
W=$(echo $MON | cut -dx -f1)
H=$(echo $MON | cut -dx -f2 | cut -d+ -f1)
X=$(echo $MON | cut -d+ -f2)
Y=$(echo $MON | cut -d+ -f3)

~/.local/bin/tdrop \
    -w $W -h $((H/2)) -x $X -y $Y \
    -a -n yakudash \
    kitty \
    -o font_size=14 \
    -o background=#080a0c \
    -o foreground=#c8d0d8 \
    -o window_padding_width=2 \
    -o confirm_os_window_close=0
