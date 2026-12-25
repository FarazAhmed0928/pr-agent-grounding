#!/bin/bash
# Usage: bash experiments/scripts/run_baseline.sh s002 s003 ...   (runs 1 to 3 for each sample)
if [ -z "$CONFIG__MODEL" ]; then echo "Settings not loaded. Run: source ~/.pragent_env"; exit 1; fi
if ! curl -s http://localhost:11434 > /dev/null; then echo "Ollama server is not running."; exit 1; fi
commit=$(git rev-parse HEAD)
for id in "$@"; do
  if [ ! -f experiments/samples/$id/$id.diff ]; then
    (cd experiments/samples/$id && git diff --no-index -- /dev/null code.py > $id.diff)
  fi
  for n in 1 2 3; do
    out=experiments/runs/${id}_run$n
    if [ -f $out.json ]; then continue; fi
    uv run python -m pr_agent.cli --diff-file experiments/samples/$id/$id.diff --output $out.md --json-output $out.json review > $out.log 2>&1
    echo "model=$CONFIG__MODEL context=$CONFIG__CUSTOM_MODEL_MAX_TOKENS date=$(date) repo_commit=$commit" > $out.meta
    if [ -f $out.json ]; then echo "$id run $n done"; else echo "$id run $n FAILED (see $out.log)"; fi
  done
done
