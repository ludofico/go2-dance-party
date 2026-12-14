#!/bin/sh
# Start the Go2 dance show: beat maps (only if missing) → choreographies → player.
#   ./start.sh          robot (needs GO2_IP and GO2_AES_KEY, e.g. in .env — never committed)
#   ./start.sh --dry    no robot
set -e
cd "$(dirname "$0")"
[ -f .env ] && . ./.env && export GO2_IP GO2_AES_KEY
case " $* " in
  *" --dry "*) ;;
  *) : "${GO2_IP:?set GO2_IP in .env}" "${GO2_AES_KEY:?set GO2_AES_KEY in .env}" ;;
esac

SONGS="all-i-want"  # the show: one song, compiled from choreo/all-i-want.story.json
for s in $SONGS; do
  [ -f "choreo/$s.beatmap.json" ] || .venv/bin/python tools/beatmap.py "assets/songs/$s.mp3"
done
.venv/bin/python tools/choreo.py $SONGS
mkdir -p logs
LOG="logs/show-$(date +%Y%m%d-%H%M%S).log"
echo "log: $LOG"
.venv/bin/python -u tools/player.py "$@" 2>&1 | tee "$LOG"
