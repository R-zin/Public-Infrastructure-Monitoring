@echo off

REM Activate virtual environment if it exists
if exist venv\Scripts\activate.bat (
    call venv\Scripts\activate.bat
) else if exist env\Scripts\activate.bat (
    call env\Scripts\activate.bat
)

REM Check if .env file exists
if not exist .env (
    echo Warning: .env file not found. Please create one with OPENROUTER_API_KEY
    echo You can copy .env.example to .env and add your API key
)

REM Run the FastAPI server
uvicorn main:app --reload --host 0.0.0.0 --port 8000

pause

