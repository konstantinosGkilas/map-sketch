#!/bin/bash

echo "Starting Selenium Grid..."
/opt/bin/entry_point.sh &

echo "Waiting for Selenium Grid to be ready..."
for i in $(seq 1 30); do
    if curl -sf http://localhost:4444/wd/hub/status > /dev/null 2>&1; then
        echo "Selenium Grid is ready."
        break
    fi
    sleep 1
done

cd /opt/map-sketcher
. venv/bin/activate
python3 main.py
