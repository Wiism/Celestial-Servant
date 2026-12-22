#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
umask 077
reader=GuildReader/.venv/bin/python
bot=DiscordBot/.venv/bin/python
need() {
    if [[ ! -x "$1" ]]; then
        echo 'Run bash mint.sh setup first.' >&2
        exit 1
    fi
}
case "${1:-start}" in
    setup)
        python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3,10) else "Use Python 3.10 or newer.")'
        for folder in GuildReader DiscordBot; do
            python3 -m venv "$folder/.venv"
        done
        "$reader" -m pip install -r GuildReader/requirements-linux.txt
        "$bot" -m pip install -r DiscordBot/requirements.txt
        mkdir -p GuildReader/output DiscordBot/data
        if [[ ! -e DiscordBot/.env ]]; then
            cp DiscordBot/.env.example DiscordBot/.env
            echo 'Fill in DiscordBot/.env before starting Discord.'
        fi
        chmod 600 DiscordBot/.env
        "$reader" -c 'import cv2, numpy, Xlib'
        "$bot" -c 'import discord, dotenv'
        echo 'Ready. Run bash mint.sh start in the Mint desktop.'
        ;;
    probe) need "$reader"; exec "$reader" -B GuildReader/app/guild.py --probe ;;
    check) need "$bot"; exec "$bot" -B DiscordBot/bot.py --check ;;
    reader) need "$reader"; exec "$reader" -B GuildReader/app/guild.py ;;
    bot) need "$bot"; exec "$bot" -B DiscordBot/bot.py ;;
    start)
        need "$reader"
        need "$bot"
        "$reader" -B -c 'import sys; sys.path.insert(0,"GuildReader/app"); from mint_x11 import X11; X11().d.close()'
        "$bot" -B -u DiscordBot/bot.py &
        bot_pid=$!
        reader_pid=
        cleanup() {
            trap - EXIT INT TERM HUP
            kill "$bot_pid" ${reader_pid:+"$reader_pid"} 2>/dev/null || true
            wait || true
        }
        trap cleanup EXIT
        trap 'exit 130' INT TERM HUP
        "$reader" -B -u GuildReader/app/guild.py &
        reader_pid=$!
        wait -n "$bot_pid" "$reader_pid"
        ;;
    *) echo 'Usage: bash mint.sh setup|start|reader|bot|probe|check' >&2; exit 2 ;;
esac
