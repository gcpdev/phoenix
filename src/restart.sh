#!/bin/bash
echo "Restarting Phoenix Backend..."

# Find and kill the process using port 5000
PID=$(lsof -t -i:5000)
if [ -n "$PID" ]; then
  kill -9 $PID
fi

# Wait a moment for the port to be released
sleep 2

# Start the server again in the background
nohup python api.py &
