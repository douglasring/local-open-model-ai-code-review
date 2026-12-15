#!/bin/bash
# Overnight code review: one fresh opencode session per round, so a stuck round cannot stop the night.
# Run from the folder that holds REVIEW.md and code/ (the code to review):
#   caffeinate -i bash run-overnight.sh NAME MODEL [rounds] [minutes per round]
#   caffeinate -i bash run-overnight.sh ds  <model>         # 60 rounds, 25 minutes at most each
#   caffeinate -i bash run-overnight.sh glm <model> 1 10            # one round, to try it
# Each NAME gets its own folder with its own WORKLIST.md and FINDINGS.md, so two models can review the same
# code side by side without touching each other's notes. Run it again later and it carries on where it stopped.
NAME=${1:?give a short name for this reviewer, for example ds}
MODEL=${2:?give the opencode model, for example <model>}
ROUNDS=${3:-60}
LIMIT=$(( ${4:-25} * 60 ))
TOP=$(pwd)
[ -d "$TOP/code" ] && [ -f "$TOP/REVIEW.md" ] || { echo "Run this from the folder that holds REVIEW.md and code/"; exit 1; }
mkdir -p "$TOP/$NAME" && cd "$TOP/$NAME" || exit 1
[ -e code ] || ln -s ../code code
cp "$TOP/REVIEW.md" REVIEW.md
if [ ! -f WORKLIST.md ]; then
  # most important first; bundled libraries are left out
  skip='/vendor/|/node_modules/|/public/assets/|/portal/patient/fwk/|/library/classes/|/phpmyadmin/|/gacl/|/library/html2pdf/|/library/smarty'
  list() { ( cd "$TOP" && find "$@" -name '*.php' 2>/dev/null | sort ); }
  { list code/interface/forms_admin; list code/interface/de_identification_forms; list code/interface/super
    list code/portal -maxdepth 1; list code/interface/patient_file; list code/portal; list code/interface
    list code/library; list code
  } | grep -Ev "$skip" | awk '!seen[$0]++ { print "[ ] " $0 }' > WORKLIST.md
  echo "Made WORKLIST.md: $(wc -l < WORKLIST.md | tr -d ' ') files." | tee -a run.log
fi
for n in $(seq 1 "$ROUNDS"); do
  if [ -f DONE ]; then echo "Review finished." | tee -a run.log; break; fi
  echo "=== $NAME round $n, $(date '+%Y-%m-%d %H:%M') ===" | tee -a run.log
  opencode run --model "$MODEL" "Read REVIEW.md and do exactly one round as it says. Then stop." >> run.log 2>&1 &
  pid=$!
  began=$(date +%s)
  ( sleep "$LIMIT"; kill "$pid" 2>/dev/null ) &
  watch=$!
  wait "$pid" 2>/dev/null
  kill "$watch" 2>/dev/null
  wait "$watch" 2>/dev/null
  took=$(( $(date +%s) - began ))
  count() { c=$(grep -c "$1" "$2" 2>/dev/null); echo "${c:-0}"; }
  [ -f timing.csv ] || echo "started,seconds,files_done,files_stuck,findings" > timing.csv
  echo "$(date -r "$began" '+%Y-%m-%d %H:%M:%S' 2>/dev/null || date '+%Y-%m-%d %H:%M:%S'),$took,$(count '^\[x\]' WORKLIST.md),$(count '^\[!\]' WORKLIST.md),$(count '^- line ' FINDINGS.md)" >> timing.csv
  if [ "$took" -lt 30 ]; then  # over in seconds: the model is probably not loaded
    echo "Round ended at once (model not answering?). Waiting 5 minutes." | tee -a run.log
    sleep "${QUICK_WAIT:-300}"
  fi
  sleep 5
done
echo "$NAME stopped at $(date '+%Y-%m-%d %H:%M'). Finished: $(grep -c '^\[x\]' WORKLIST.md), stuck: $(grep -c '^\[!\]' WORKLIST.md), left: $(grep -c '^\[ \]' WORKLIST.md)" | tee -a run.log
