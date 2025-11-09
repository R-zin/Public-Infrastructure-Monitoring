# Setup Guide

## Quick Start

### 1. Backend Setup

```bash
cd backend

# Create virtual environment
python -m venv venv

# Activate virtual environment
# On macOS/Linux:
source venv/bin/activate
# On Windows:
venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Create .env file
# Copy .env.example to .env and add your OpenRouter API key
echo "OPENROUTER_API_KEY=your_api_key_here" > .env

# Run the server
# Option 1: Use the script
./start.sh  # macOS/Linux
start.bat   # Windows

# Option 2: Manual
uvicorn main:app --reload
```

### 2. Frontend Setup

```bash
cd frontend

# Install dependencies
npm install

# Start development server
npm start
```

### 3. Get OpenRouter API Key

1. Visit https://openrouter.ai/
2. Sign up or log in
3. Go to Keys section
4. Create a new API key
5. Add it to `backend/.env` file:
   ```
   OPENROUTER_API_KEY=sk-or-v1-...
   ```

### 4. Access the Application

- Frontend: http://localhost:3000
- Backend API: http://localhost:8000
- API Docs: http://localhost:8000/docs

## Troubleshooting

### Backend Issues

1. **Port 8000 already in use**
   - Change port in `uvicorn main:app --reload --port 8001`
   - Update frontend `API_BASE_URL` in `App.js`

2. **OpenRouter API Key not working**
   - Verify the key in your OpenRouter dashboard
   - Check that the key is correctly set in `.env` file
   - Make sure there are no extra spaces or quotes

3. **Module not found errors**
   - Make sure virtual environment is activated
   - Run `pip install -r requirements.txt` again

### Frontend Issues

1. **Cannot connect to backend**
   - Verify backend is running on port 8000
   - Check CORS settings in `backend/main.py`
   - Update `API_BASE_URL` in `frontend/src/App.js` if backend is on different port

2. **npm install fails**
   - Try deleting `node_modules` and `package-lock.json`
   - Run `npm install` again
   - Check Node.js version (should be 14+)

## Project Structure

```
.
├── backend/
│   ├── main.py              # FastAPI application
│   ├── requirements.txt     # Python dependencies
│   ├── .env                 # Environment variables (create this)
│   ├── .env.example         # Environment variables template
│   ├── start.sh             # Startup script (macOS/Linux)
│   ├── start.bat            # Startup script (Windows)
│   └── cache.json           # Cache file (auto-generated)
├── frontend/
│   ├── src/
│   │   ├── App.js           # Main React component
│   │   ├── App.css          # Styles
│   │   ├── index.js         # React entry point
│   │   └── index.css        # Global styles
│   ├── public/
│   │   └── index.html       # HTML template
│   └── package.json         # Node dependencies
└── README.md
```

## API Endpoints

- `GET /` - Health check
- `GET /scrape` - Fetch RSS feed
- `POST /analyze` - Analyze article description
- `GET /news` - Get analyzed infrastructure issues

## Notes

- The first run may take longer as it analyzes all articles
- Analysis results are cached to reduce API calls
- Cache is stored in `backend/cache.json`
- Only infrastructure-related articles are shown in `/news` endpoint

