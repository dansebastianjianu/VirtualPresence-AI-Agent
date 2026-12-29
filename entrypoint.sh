#!/bin/sh
set -e

for file in LinkedIn_DJI.pdf summary.txt; do
    if [ ! -f "twin/$file" ]; then
        echo "Missing twin/$file: put it in the twin folder next to compose.yaml"
        exit 1
    fi
done

# Answers live in the /data volume, so updates never overwrite them.
# twin/qa.db is only imported the very first time.
if [ ! -f "$QA_DB" ] && [ -f twin/qa.db ]; then
    cp twin/qa.db "$QA_DB"
    echo "Imported the answers from twin/qa.db"
fi

exec python VirtuDan.py
