#!/usr/bin/env bash
# Claude Code statusLine command — based on bashrc PS1: \u@\h:\w
input=$(cat)

user=$(whoami)
host=$(hostname -s)
cwd=$(echo "$input" | jq -r '.workspace.current_dir // .cwd')
model=$(echo "$input" | jq -r '.model.display_name // empty')
effort=$(echo "$input" | jq -r '.effort.level // empty')
ctx_size=$(echo "$input" | jq -r '.context_window.context_window_size // empty')
ctx_used=$(echo "$input" | jq -r '.context_window.used_percentage // empty')
five_hr=$(echo "$input" | jq -r '.rate_limits.five_hour.used_percentage // empty')
seven_day=$(echo "$input" | jq -r '.rate_limits.seven_day.used_percentage // empty')
five_hr_reset=$(echo "$input" | jq -r '.rate_limits.five_hour.resets_at // empty')
seven_day_reset=$(echo "$input" | jq -r '.rate_limits.seven_day.resets_at // empty')

# Format a unix epoch seconds "resets_at" as "Xh Ym" remaining from now
format_time_left() {
    local reset_ts="$1"
    local now
    now=$(date +%s)
    local diff=$((reset_ts - now))
    if [ "$diff" -lt 0 ]; then
        printf "0h 0m"
        return
    fi
    local hours=$((diff / 3600))
    local minutes=$(((diff % 3600) / 60))
    printf "%sh %sm" "$hours" "$minutes"
}

# Build the prompt-style prefix: user@host:dir (green/blue, matching bashrc colors)
prefix=$(printf "\033[01;32m%s@%s\033[00m:\033[01;34m%s\033[00m" "$user" "$host" "$cwd")

# Format a raw token count (e.g. 1000000) as a short human string (e.g. 1M / 200K)
format_ctx_size() {
    local n="$1"
    if [ "$((n % 1000000))" -eq 0 ] && [ "$n" -ge 1000000 ]; then
        printf "%sM" "$((n / 1000000))"
    elif [ "$((n % 1000))" -eq 0 ] && [ "$n" -ge 1000 ]; then
        printf "%sK" "$((n / 1000))"
    else
        printf "%s" "$n"
    fi
}

# Append model name, with effort level and context window size when available
extras=""
if [ -n "$model" ]; then
    tags=()
    [ -n "$effort" ] && tags+=("$effort")
    [ -n "$ctx_size" ] && tags+=("$(format_ctx_size "$ctx_size") ctx")
    if [ "${#tags[@]}" -gt 0 ]; then
        joined="${tags[0]}"
        for t in "${tags[@]:1}"; do
            joined="$joined, $t"
        done
        extras="$model (${joined})"
    else
        extras="$model"
    fi
fi

# Usage (ctx / 5h / 7d) now shows as mini bars above the prompt (usage-dock mod)

# Compose final line
if [ -n "$extras" ]; then
    printf "%s  \033[0;90m[%s]\033[0m\n" "$prefix" "$extras"
else
    printf "%s\n" "$prefix"
fi
