#!/bin/bash

# Activate virtual environment if it exists
if [ -d "venv" ]; then
    source venv/bin/activate
elif [ -d "env" ]; then
    source env/bin/activate
fi

# Check if .env file exists
if [ ! -f ".env" ]; then
    echo "Warning: .env file not found. Please create one with OPENROUTER_API_KEY"
    echo "You can copy .env.example to .env and add your API key"
fi

# Run the FastAPI server
uvicorn main:app --reload --host 0.0.0.0 --port 8000

