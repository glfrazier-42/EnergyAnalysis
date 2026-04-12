#!/bin/bash
# scripts/run_monitor.sh
WEBHOOK="https://discord.com/api/webhooks/..."  # hardcoded, not in pass

DIR=`dirname($0)`

cd $DIR/..

PYTHONPATH=src:../PracticalClaude/src python scripts/sense_monitor.py >> logs/sense_monitor.log 2>&1
EXIT=$?

if [ $EXIT -ne 0 ]; then
    MSG="❌ sense_monitor failed (exit $EXIT) at $(date)"
    curl -s -H "Content-Type: application/json" \
         -d "{\"content\": \"$MSG\"}" "$WEBHOOK"
fi
