#!/bin/bash
# The whole plan (plans/plan.tsv, 706 lines) with scripts/campaign.sh, its console kept in
# testbed/oai/campaign_console_<UTC start>.txt.
#   bash scripts/run_campaign.sh
# A line whose run is already in the manifest is skipped.  campaign.sh checks the images and fixtures before the first
# run and starts nothing when one is missing.
HERE=$(cd "$(dirname "$0")" && pwd); D=$(dirname "$HERE")
[ -f "$HERE/local.env" ] && . "$HERE/local.env"
: "${EBAR_STACK_ROOT:?set EBAR_STACK_ROOT (scripts/local.env.example)}"
mkdir -p $EBAR_STACK_ROOT/console
LOG=$D/campaign_console_$(date -u +%Y%m%dT%H%M%SZ).txt
echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) campaign started; console: $LOG"
bash $HERE/campaign.sh 2>&1 | tee -a $LOG
echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) campaign.sh ended" | tee -a $LOG
