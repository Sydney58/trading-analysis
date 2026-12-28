#!/bin/bash
source "$HOME/.sniper_env"
cd /home/k/trading-analysis/app/services/sniper-trading || exit 1
python3 paper_scheduler.py >> paper_log.txt 2>&1
