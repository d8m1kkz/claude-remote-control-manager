#!/usr/bin/env bash
# Starts and stops "claude remote-control" for the project folders next to the folder of this script.
# Each server runs in its own tmux session on a separate tmux socket.
#
#   rc.sh status          JSON list of folders and their state
#   rc.sh start FOLDER    start the server in the background
#   rc.sh stop FOLDER     stop the server
#   rc.sh attach FOLDER   open the server terminal (to answer its questions)
#
# States and how servers work: see CLAUDE.md and rc.md.

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECTS_DIR="$(dirname "$SCRIPT_DIR")"
CONF="$SCRIPT_DIR/rc.conf"
SOCKET="rc"
# wsl.exe -e does not read ~/.profile, so claude runs in a login shell to get the user PATH.
# ANTHROPIC_* are removed after the profile is read, otherwise the server does not start.
RUN='unset ANTHROPIC_BASE_URL ANTHROPIC_API_KEY ANTHROPIC_AUTH_TOKEN; exec claude remote-control'

if [[ ! -f "$CONF" ]]; then
    cat > "$CONF" <<'EOF'
# Folders to hide: bash patterns separated by spaces
HIDE="~* .*"
EOF
fi
source "$CONF"

t() { tmux -L "$SOCKET" "$@"; }

fail() { echo "$1" >&2; exit 1; }

hidden() {
    local pat
    set -f
    for pat in $HIDE; do
        if [[ "$1" == $pat ]]; then set +f; return 0; fi
    done
    set +f
    return 1
}

folders() {
    local d name
    for d in "$PROJECTS_DIR"/*/; do
        [[ -d "$d" ]] || continue
        name="$(basename "$d")"
        hidden "$name" || echo "$name"
    done
}

# tmux does not allow "." and ":" in session names
session() { echo "${1//[.:]/_}"; }

state() {
    local s info
    s="$(session "$1")"
    info="$(t list-panes -t "=$s:" -F '#{pane_dead} #{pane_dead_status}' 2>/dev/null)" || { echo stopped; return; }
    case "$info" in
        "0 "*) echo running ;;
        "1 0") echo stopped ;;
        *)     echo failed ;;
    esac
}

# The question is shown in the last lines of the server terminal
asking() {
    t capture-pane -p -t "=$(session "$1"):" 2>/dev/null | grep -v '^[[:space:]]*$' | tail -n 5 |
        grep -qF 'Enable Remote Control?'
}

check_folder() {
    [[ -n "$1" ]] || fail "folder name is required"
    [[ "$1" != */* && -d "$PROJECTS_DIR/$1" ]] || fail "folder not found: $1"
    ! hidden "$1" || fail "folder is hidden: $1"
}

cmd_status() {
    local name first=1 json st
    printf '['
    while read -r name; do
        st="$(state "$name")"
        [[ "$st" == running ]] && asking "$name" && st=asking
        json="${name//\\/\\\\}"
        json="${json//\"/\\\"}"
        (( first )) || printf ','
        first=0
        printf '{"name":"%s","state":"%s"}' "$json" "$st"
    done < <(folders)
    printf ']\n'
}

cmd_start() {
    check_folder "$1"
    local s
    s="$(session "$1")"
    [[ "$(state "$1")" != running ]] || fail "already running: $1"
    t kill-session -t "=$s" 2>/dev/null
    t start-server \; set-option -g remain-on-exit on \; \
        new-session -d -s "$s" -c "$PROJECTS_DIR/$1" bash -lc "$RUN"
}

cmd_stop() {
    check_folder "$1"
    local s i
    s="$(session "$1")"
    t has-session -t "=$s" 2>/dev/null || fail "not running: $1"
    if [[ "$(state "$1")" == running ]]; then
        t send-keys -t "=$s:" C-c
        for i in {1..10}; do
            [[ "$(state "$1")" == running ]] || break
            sleep 0.5
        done
    fi
    t kill-session -t "=$s"
}

cmd_attach() {
    check_folder "$1"
    local s
    s="$(session "$1")"
    t has-session -t "=$s" 2>/dev/null || fail "not running: $1"
    t attach-session -t "=$s"
}

case "$1" in
    status) cmd_status ;;
    start)  cmd_start "$2" ;;
    stop)   cmd_stop "$2" ;;
    attach) cmd_attach "$2" ;;
    *)      fail "usage: rc.sh status | start FOLDER | stop FOLDER | attach FOLDER" ;;
esac
