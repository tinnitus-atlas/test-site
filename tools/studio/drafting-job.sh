#!/usr/bin/env bash
# Daily drafting job for a computer that runs a local model server (for example LM Studio).
# Started by the scheduled job in drafting.plist.template: daily, and again at login, so a run missed while the
# computer was off or asleep happens as soon as it is back. Does nothing when there is nothing approved to draft.
#
# Settings come from a file outside the repository (default ~/.config/kg-drafting.env, permissions 600):
#   REPO_DIR=/absolute/path/to/a/clone/of/the/repository
#   DRAFTER_BASE_URL=http://localhost:1234/v1      # LM Studio's local server
#   DRAFTER_MODEL=<model id exactly as GET $DRAFTER_BASE_URL/models lists it>
# Optional, for the summary check with a second local model from a different family (see kgkit/summary_check.py):
#   CHECKER_MODEL=<model id of the checking model>    CHECKER_BASE_URL (default: DRAFTER_BASE_URL)
# The clone must be able to push branches and use the GitHub CLI (gh) as the trusted bot account.
set -uo pipefail

ENV_FILE="${KG_DRAFTING_ENV:-$HOME/.config/kg-drafting.env}"
log() { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $*"; }

# Scheduled jobs on macOS start with a bare PATH (/usr/bin:/bin:/usr/sbin:/sbin), which misses Homebrew's tools
# (gh, a newer python3) and LM Studio's lms. Add their usual places so the job finds the same tools as a terminal.
export PATH="/opt/homebrew/bin:/usr/local/bin:$HOME/.lmstudio/bin:$PATH"

# Always send the readiness report (heartbeat) when the job ends, also when it stops early (model server down, a
# failed step), so a stalled job is seen without anyone looking at the computer. Only once this computer's own
# settings file has been read: a copy run anywhere else (a test, another computer) never reports as the drafting one.
SETTINGS_READ=0
heartbeat() {
  local code=$?
  if [ "$SETTINGS_READ" = 1 ] && [ -n "${REPO_DIR:-}" ] && [ -f "$REPO_DIR/tools/studio/doctor.sh" ]; then
    REPO_DIR="$REPO_DIR" bash "$REPO_DIR/tools/studio/doctor.sh" --publish --last-exit "$code" >/dev/null 2>&1
  fi
  exit "$code"
}
trap heartbeat EXIT

[ -f "$ENV_FILE" ] || { log "settings file $ENV_FILE not found; nothing done"; exit 2; }
# shellcheck disable=SC1090
. "$ENV_FILE"
SETTINGS_READ=1
: "${REPO_DIR:?REPO_DIR missing in $ENV_FILE}" "${DRAFTER_BASE_URL:?DRAFTER_BASE_URL missing}" "${DRAFTER_MODEL:?DRAFTER_MODEL missing}"
export DRAFTER_BASE_URL DRAFTER_MODEL
[ -n "${DRAFTER_API_KEY:-}" ] && export DRAFTER_API_KEY

# LM Studio's command-line tool, if installed: used to start the server and load the model with fixed settings, so
# neither depends on the app's "start on login" setting or on per-model presets (which on-demand loading has been
# reported to ignore). Optional settings: LMS_BIN, DRAFTER_CONTEXT (default 16384).
LMS="${LMS_BIN:-$(command -v lms 2>/dev/null || echo "$HOME/.lmstudio/bin/lms")}"
[ -x "$LMS" ] || LMS=""
AUTH=()
[ -n "${DRAFTER_API_KEY:-}" ] && AUTH=(-H "Authorization: Bearer $DRAFTER_API_KEY")
server_up() { curl -fsS --max-time 5 ${AUTH[@]+"${AUTH[@]}"} "$DRAFTER_BASE_URL/models" >/dev/null 2>&1; }

if ! server_up && [ -n "$LMS" ]; then
  log "model server not running; starting it"
  "$LMS" server start >/dev/null 2>&1 || true
  sleep 5
fi
# The model server must be up; if not, stop quietly: the next scheduled run or login tries again.
if ! server_up; then
  code="$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 "$DRAFTER_BASE_URL/models" 2>/dev/null || echo 000)"
  if [ "$code" = "401" ] || [ "$code" = "403" ]; then
    log "model server requires an API key: set DRAFTER_API_KEY in $ENV_FILE"
    exit 2
  fi
  log "model server not reachable at $DRAFTER_BASE_URL; will try again at the next run"
  exit 0
fi
if [ -n "$LMS" ] && ! "$LMS" ps 2>/dev/null | grep -qF "$DRAFTER_MODEL"; then
  log "loading the drafting model"
  "$LMS" load "$DRAFTER_MODEL" --context-length "${DRAFTER_CONTEXT:-16384}" -y >/dev/null 2>&1 \
    || log "could not load the model with fixed settings; the server will load it on the first request"
fi

cd "$REPO_DIR" || { log "REPO_DIR $REPO_DIR not found"; exit 2; }
git checkout -q main >/dev/null 2>&1 && git pull -q --ff-only origin main >/dev/null 2>&1 || log "could not update the clone first"
# Every switched-on hub section (hub.yaml) gets its own drafts, summary check and extraction test, main section first.
# Its settings, records, reports folder, title tag and branch prefix come from: python3 -m kgkit.hub env --id <id>.
SECTIONS="$(python3 -m kgkit.hub ids 2>/dev/null)" || { log "could not read hub.yaml"; SECTIONS="main"; }

section_job() {
  local id="$1" c
  eval "$(python3 -m kgkit.hub env --id "$id")" || { log "section $id: could not read its settings"; return 2; }
  local TAG="${SECTION_TAG:-}" BS="${BRANCH_SECTION:-}" DAY
  DAY="$(date -u +%Y-%m-%d)"
  log "section ${id}: drafting with $DRAFTER_MODEL"
  ./run_drafts.sh
  c=$?
  log "section ${id}: drafting finished with exit code $c"

  # Summary check with the second local model, when one is set. Results go to main through their own pull request.
  if [ -n "${CHECKER_MODEL:-}" ]; then
    export CHECKER_BASE_URL="${CHECKER_BASE_URL:-$DRAFTER_BASE_URL}" CHECKER_MODEL
    [ -n "${CHECKER_API_KEY:-${DRAFTER_API_KEY:-}}" ] && export CHECKER_API_KEY="${CHECKER_API_KEY:-$DRAFTER_API_KEY}"
    if [ -n "$LMS" ] && ! "$LMS" ps 2>/dev/null | grep -qF "$CHECKER_MODEL"; then
      log "loading the checking model"
      "$LMS" load "$CHECKER_MODEL" --context-length "${CHECKER_CONTEXT:-16384}" -y >/dev/null 2>&1 \
        || log "could not load the checking model with fixed settings; the server will load it on the first request"
    fi
    if git checkout -q main >/dev/null 2>&1 && git pull -q --ff-only origin main >/dev/null 2>&1; then
      local SC
      SC="$(dirname "$RECORDS")/summary_checks.json"
      log "summary check: $(python3 -m kgkit.summary_check --config "$CONFIG" --records "$RECORDS" \
        --state "$SC" --reports "$REPORTS" 2>/dev/null | tail -n 1)"
      if [ -n "$(git status --porcelain -- "$SC")" ]; then
        tools/publish_via_pr.sh "studio/${BS}summary-checks-$DAY" "Update summary checks ${TAG}$DAY" "$SC" >/dev/null 2>&1 \
          && log "summary check results sent for merging" || log "could not publish the summary check results"
      fi
    else
      log "summary check skipped: could not update the clone"
    fi
  fi
  # Evidence extraction test: the field registry's draft fields on a fixed test set (settings: extraction.test_trials,
  # extraction.test_cap). Report only; the report reaches main through its own pull request, so nobody relays it.
  if git checkout -q main >/dev/null 2>&1 && git pull -q --ff-only origin main >/dev/null 2>&1; then
    local TRIALS CAP EX="$REPORTS/extraction"
    TRIALS="$(python3 -c "import sys,yaml;c=yaml.safe_load(open(sys.argv[1]));print(' '.join('--trial '+t for t in (c.get('extraction') or {}).get('test_trials') or []))" "$CONFIG" 2>/dev/null)"
    CAP="$(python3 -c "import sys,yaml;c=yaml.safe_load(open(sys.argv[1]));print((c.get('extraction') or {}).get('test_cap',10))" "$CONFIG" 2>/dev/null || echo 10)"
    if [ -n "$TRIALS" ]; then
      mkdir -p "$EX"
      # shellcheck disable=SC2086
      if python3 -m kgkit.extract --config "$CONFIG" --records "$RECORDS" \
           --reports "$EX" --cap "$CAP" --test $TRIALS >/dev/null 2>&1; then
        log "extraction test: $(sed -n 3,4p "$EX/extract_run.md" | tr '\n' ' ')"
        tools/publish_via_pr.sh "studio/${BS}extraction-test-$DAY" "Extraction test ${TAG}$DAY" \
          "$EX/extract_run.md" "$EX/extract_run.json" >/dev/null 2>&1 \
          && log "extraction test report sent for merging" || log "could not publish the extraction test report"
      else
        log "extraction test failed to run"
      fi
    fi
  else
    log "extraction test skipped: could not update the clone"
  fi
  return $c
}

code=0
for id in $SECTIONS; do
  ( section_job "$id" )
  c=$?
  [ "$c" -gt "$code" ] && code=$c
done
# The readiness report (no paths, names or model ids) is sent by the heartbeat on exit, above.
exit $code
