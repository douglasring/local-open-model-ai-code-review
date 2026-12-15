#!/bin/bash
# Keep safe copies of each reviewer's files while the reviews run, and shout if a findings file shrinks.
# Why: on Nov 19 one round rewrote FINDINGS.md and hours of findings were gone from it.
# Run from the trial folder, in its own terminal window, and leave it:
#   caffeinate -i bash watch-backups.sh            # looks every 5 minutes at ds and glm
#   caffeinate -i bash watch-backups.sh 60 ds glm  # every 60 seconds
# Copies go to ../review-backups/NAME/ (outside the folders the models work in):
#   latest/  the newest good copy;  hourly/  one copy per hour;  ALERT.txt  if a findings file shrank.
EVERY=${1:-300}; shift
NAMES=${*:-ds glm}
TOP=$(pwd); OUT="$TOP/../review-backups"
count() { c=$(grep -c '^- line' "$1" 2>/dev/null); echo "${c:-0}"; }
echo "Watching: $NAMES, every $EVERY seconds. Copies in $OUT. Ctrl-C stops the watching only."
while true; do
  for n in $NAMES; do
    [ -f "$TOP/$n/FINDINGS.md" ] || continue
    mkdir -p "$OUT/$n/latest" "$OUT/$n/hourly"
    now=$(count "$TOP/$n/FINDINGS.md"); good=$(count "$OUT/$n/latest/FINDINGS.md")
    if [ "$now" -lt "$good" ]; then
      msg="$(date '+%Y-%m-%d %H:%M') $n: FINDINGS.md went from $good findings to $now. The good copy is kept in $OUT/$n/latest and is no longer updated."
      echo "!!! $msg" | tee -a "$OUT/$n/ALERT.txt"
      osascript -e "display notification \"$n findings file shrank: $good to $now\" with title \"Code review\" sound name \"Basso\"" 2>/dev/null
      cp "$TOP/$n/FINDINGS.md" "$OUT/$n/FINDINGS-shrunk-$(date '+%m%d-%H%M').md"
      cp "$TOP/$n/run.log" "$TOP/$n/WORKLIST.md" "$TOP/$n/timing.csv" "$OUT/$n/" 2>/dev/null
      continue
    fi
    cp "$TOP/$n/FINDINGS.md" "$TOP/$n/WORKLIST.md" "$TOP/$n/timing.csv" "$TOP/$n/run.log" "$OUT/$n/latest/" 2>/dev/null
    hour="$OUT/$n/hourly/FINDINGS-$(date '+%m%d-%H')00.md"
    [ -f "$hour" ] || cp "$TOP/$n/FINDINGS.md" "$hour"
  done
  echo "$(date '+%H:%M') $(for n in $NAMES; do printf '%s %s findings  ' "$n" "$(count "$TOP/$n/FINDINGS.md")"; done)"
  sleep "$EVERY"
done
