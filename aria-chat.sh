#!/bin/bash
# Terminal-based AI chat with ARIA via Ollama

GREEN='\033[0;32m'
CYAN='\033[0;36m'
DIM='\033[0;90m'
BOLD='\033[1m'
NC='\033[0m'

echo -e "${CYAN}${BOLD}═══ ARIA — Ship Brain AI ═══${NC}"
echo -e "${DIM}Powered by Ollama (llama3.2)${NC}"
echo -e "${GREEN}ARIA:${NC} Online and listening, Captain."
echo ""

while true; do
    echo -ne "${CYAN}You: ${NC}"
    read -r input

    if [ -z "$input" ]; then continue; fi
    if [ "$input" = "quit" ] || [ "$input" = "exit" ]; then break; fi

    echo -ne "${GREEN}ARIA: ${NC}"

    response=$(curl -s http://localhost:11434/api/generate \
        -d "{
            \"model\": \"llama3.2\",
            \"prompt\": \"You are ARIA, a sentient ship brain AI. Be concise, helpful, witty. 1-3 sentences.\n\nUser: $input\nARIA:\",
            \"stream\": false,
            \"options\": {\"num_predict\": 150}
        }" 2>/dev/null | python3 -c "import sys,json; print(json.load(sys.stdin).get('response','Ollama not responding.').strip())" 2>/dev/null)

    if [ -z "$response" ]; then
        echo "I can't reach Ollama. Is it running?"
    else
        echo -e "$response"
    fi
    echo ""
done
