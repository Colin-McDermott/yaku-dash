#!/bin/bash
# Terminal-based system stats — runs in a tmux pane
# Updates every 2 seconds with colors

GREEN='\033[0;32m'
CYAN='\033[0;36m'
YELLOW='\033[0;33m'
RED='\033[0;31m'
DIM='\033[0;90m'
BOLD='\033[1m'
NC='\033[0m'

while true; do
    clear

    echo -e "${CYAN}${BOLD}═══ SYSTEM MONITOR ═══${NC}"
    echo ""

    # CPU
    CPU=$(top -bn1 | grep "Cpu(s)" | awk '{print $2}')
    CPU_FREQ=$(cat /proc/cpuinfo | grep "cpu MHz" | head -1 | awk '{printf "%.0f", $4}')
    CPU_INT=${CPU%.*}
    if [ "$CPU_INT" -gt 80 ]; then COLOR=$RED
    elif [ "$CPU_INT" -gt 50 ]; then COLOR=$YELLOW
    else COLOR=$GREEN; fi
    BAR=$(printf '█%.0s' $(seq 1 $((CPU_INT / 5))))
    EMPTY=$(printf '░%.0s' $(seq 1 $((20 - CPU_INT / 5))))
    echo -e "${DIM}CPU${NC}  ${COLOR}${BAR}${DIM}${EMPTY}${NC} ${COLOR}${CPU}%${NC} ${DIM}${CPU_FREQ}MHz${NC}"

    # RAM
    RAM_INFO=$(free -m | grep Mem)
    RAM_USED=$(echo $RAM_INFO | awk '{print $3}')
    RAM_TOTAL=$(echo $RAM_INFO | awk '{print $2}')
    RAM_PCT=$((RAM_USED * 100 / RAM_TOTAL))
    if [ "$RAM_PCT" -gt 80 ]; then COLOR=$RED
    elif [ "$RAM_PCT" -gt 60 ]; then COLOR=$YELLOW
    else COLOR=$GREEN; fi
    BAR=$(printf '█%.0s' $(seq 1 $((RAM_PCT / 5))))
    EMPTY=$(printf '░%.0s' $(seq 1 $((20 - RAM_PCT / 5))))
    echo -e "${DIM}RAM${NC}  ${COLOR}${BAR}${DIM}${EMPTY}${NC} ${COLOR}${RAM_PCT}%${NC} ${DIM}$((RAM_USED/1024))/$((RAM_TOTAL/1024))G${NC}"

    # GPU
    if command -v nvidia-smi &>/dev/null; then
        GPU_INFO=$(nvidia-smi --query-gpu=utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw,fan.speed,clocks.gr --format=csv,noheader,nounits 2>/dev/null)
        if [ -n "$GPU_INFO" ]; then
            GPU_UTIL=$(echo $GPU_INFO | cut -d',' -f1 | tr -d ' ')
            VRAM_USED=$(echo $GPU_INFO | cut -d',' -f2 | tr -d ' ')
            VRAM_TOTAL=$(echo $GPU_INFO | cut -d',' -f3 | tr -d ' ')
            GPU_TEMP=$(echo $GPU_INFO | cut -d',' -f4 | tr -d ' ')
            GPU_POWER=$(echo $GPU_INFO | cut -d',' -f5 | tr -d ' ')
            GPU_FAN=$(echo $GPU_INFO | cut -d',' -f6 | tr -d ' ')
            GPU_CLOCK=$(echo $GPU_INFO | cut -d',' -f7 | tr -d ' ')

            VRAM_PCT=$((VRAM_USED * 100 / VRAM_TOTAL))

            if [ "$GPU_UTIL" -gt 80 ]; then COLOR=$RED
            elif [ "$GPU_UTIL" -gt 50 ]; then COLOR=$YELLOW
            else COLOR=$GREEN; fi
            BAR=$(printf '█%.0s' $(seq 1 $((GPU_UTIL / 5))))
            EMPTY=$(printf '░%.0s' $(seq 1 $((20 - GPU_UTIL / 5))))
            echo -e "${DIM}GPU${NC}  ${COLOR}${BAR}${DIM}${EMPTY}${NC} ${COLOR}${GPU_UTIL}%${NC} ${DIM}${GPU_CLOCK}MHz${NC}"

            BAR=$(printf '█%.0s' $(seq 1 $((VRAM_PCT / 5))))
            EMPTY=$(printf '░%.0s' $(seq 1 $((20 - VRAM_PCT / 5))))
            echo -e "${DIM}VRAM${NC} ${YELLOW}${BAR}${DIM}${EMPTY}${NC} ${YELLOW}${VRAM_PCT}%${NC} ${DIM}${VRAM_USED}/${VRAM_TOTAL}MB${NC}"

            if [ "$GPU_TEMP" -gt 80 ]; then TCOLOR=$RED
            elif [ "$GPU_TEMP" -gt 65 ]; then TCOLOR=$YELLOW
            else TCOLOR=$GREEN; fi
            echo -e "${DIM}Temp${NC} ${TCOLOR}${GPU_TEMP}°C${NC}  ${DIM}Fan${NC} ${GPU_FAN}%  ${DIM}Power${NC} ${GPU_POWER}W"
        fi
    fi

    echo ""

    # Disk
    DISK_INFO=$(df -h / | tail -1)
    DISK_USED=$(echo $DISK_INFO | awk '{print $3}')
    DISK_TOTAL=$(echo $DISK_INFO | awk '{print $2}')
    DISK_PCT=$(echo $DISK_INFO | awk '{print $5}' | tr -d '%')
    echo -e "${DIM}Disk${NC} ${DISK_USED}/${DISK_TOTAL} (${DISK_PCT}%)"

    # Network
    NET=$(cat /proc/net/dev | grep -E "enp|wlp|eth" | head -1 | awk '{printf "↓%.0fMB ↑%.0fMB", $2/1048576, $10/1048576}')
    echo -e "${DIM}Net${NC}  ${NET}"

    echo ""

    # Ollama
    if curl -s -m1 http://localhost:11434/api/tags >/dev/null 2>&1; then
        echo -e "${GREEN}● Ollama Online${NC}"
    else
        echo -e "${RED}○ Ollama Offline${NC}"
    fi

    # Uptime
    echo -e "${DIM}Up$(uptime -p | sed 's/up //')${NC}"

    sleep 2
done
