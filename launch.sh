#!/bin/bash
# Launch YakuDash layout in Yakuake using tmux
# Yakuake handles the dropdown (F12), tmux handles the layout

SESSION="yakudash"
DIR="$HOME/yaku-dash"

# Kill existing session
tmux kill-session -t $SESSION 2>/dev/null

# Create tmux session with 3 panes:
# ┌─────────────────────────┬──────────┐
# │                         │  Stats   │
# │       Terminal          │──────────│
# │                         │ AI Chat  │
# └─────────────────────────┴──────────┘

tmux new-session -d -s $SESSION -x 200 -y 50

# Main pane is terminal (left)
# Split right for stats
tmux split-window -h -t $SESSION -p 30

# Split right pane vertically for AI chat
tmux split-window -v -t $SESSION

# Run stats in top-right
tmux send-keys -t $SESSION:0.1 "bash $DIR/stats.sh" Enter

# Run AI chat in bottom-right
tmux send-keys -t $SESSION:0.2 "bash $DIR/aria-chat.sh" Enter

# Select main terminal pane
tmux select-pane -t $SESSION:0.0

# Send to Yakuake if running
if qdbus org.kde.yakuake /yakuake/sessions org.kde.yakuake.runCommand "tmux attach -t $SESSION" 2>/dev/null; then
    echo "Attached to Yakuake — press F12 to toggle"
else
    # Fallback: just attach in current terminal
    echo "Yakuake not available, attaching here"
    tmux attach -t $SESSION
fi
