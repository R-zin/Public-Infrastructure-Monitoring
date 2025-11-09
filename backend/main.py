from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
import httpx
import feedparser
import os
from datetime import datetime
import json
import hashlib
import re
from dotenv import load_dotenv
from dateutil import parser as date_parser

load_dotenv()

app = FastAPI(title="India News Monitoring API")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Cache storage (in production, use Redis or similar)
cache = {}
CACHE_FILE = os.path.join(os.path.dirname(__file__), "cache.json")

# Load cache from file if it exists
def load_cache():
    global cache
    if os.path.exists(CACHE_FILE):
        try:
            with open(CACHE_FILE, 'r') as f:
                cache = json.load(f)
        except:
            cache = {}

# Save cache to file
def save_cache():
    with open(CACHE_FILE, 'w') as f:
        json.dump(cache, f, indent=2)

# Initialize cache on startup
load_cache()

# RSS Feed URLs
RSS_FEEDS = [
    {
        "url": "https://www.onmanorama.com/kerala.feeds.onmrss.xml",
        "name": "Onmanorama Kerala",
        "source": "onmanorama"
    },
    {
        "url": "https://feeds.feedburner.com/ndtvnews-cities-news",
        "name": "NDTV Cities News",
        "source": "ndtv"
    }
]

# Models
class NewsItem(BaseModel):
    title: str
    summary: str
    severity: str
    location: str
    link: str
    pubDate: str
    category: str  # "infrastructure" or "social"
    source: str  # RSS feed source name

class RSSItem(BaseModel):
    title: str
    link: str
    pubDate: str
    description: str

class AnalyzeRequest(BaseModel):
    description: str

class AnalyzeResponse(BaseModel):
    summary: str
    severity: str
    location: str
    category: str  # "infrastructure" or "social"

def get_cache_key(text: str) -> str:
    """Generate cache key from text"""
    return hashlib.md5(text.encode()).hexdigest()

async def fetch_rss_feed(feed_url: str) -> list:
    """Fetch and parse an RSS feed, return list of entries"""
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(feed_url)
            response.raise_for_status()
            feed = feedparser.parse(response.text)
            return feed.entries
    except Exception as e:
        print(f"Error fetching RSS feed {feed_url}: {str(e)}")
        return []

def extract_json_from_text(text: str) -> dict:
    """Extract JSON object from text, handling various formats"""
    text = text.strip()
    
    # Try direct parsing first
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    
    # Remove markdown code blocks
    if text.startswith("```"):
        parts = text.split("```")
        if len(parts) >= 3:
            text = parts[1]
            if text.startswith("json"):
                text = text[4:]
            elif text.startswith("\njson"):
                text = text[5:]
            text = text.strip()
    
    # Find JSON object boundaries
    start_idx = text.find('{')
    if start_idx == -1:
        raise ValueError("No JSON object found in text")
    
    # Find matching closing brace
    brace_count = 0
    end_idx = start_idx
    
    for i in range(start_idx, len(text)):
        if text[i] == '{':
            brace_count += 1
        elif text[i] == '}':
            brace_count -= 1
            if brace_count == 0:
                end_idx = i
                break
    
    if brace_count != 0:
        raise ValueError("Unbalanced braces in JSON")
    
    json_str = text[start_idx:end_idx + 1]
    
    try:
        return json.loads(json_str)
    except json.JSONDecodeError as e:
        raise ValueError(f"Invalid JSON: {str(e)}")

async def analyze_with_grok(description: str) -> dict:
    """Analyze article description using Grok-Fast via OpenRouter"""
    cache_key = get_cache_key(description)
    
    # Check cache first
    if cache_key in cache:
        return cache[cache_key]
    
    # Prepare prompt
    prompt = f"""Analyze the following news article from India (could be from Kerala, Delhi, Mumbai, or other cities) and classify it into one of two categories:

1. INFRASTRUCTURE: Public infrastructure issues (roads, bridges, buildings, water supply, electricity, transportation, public facilities, etc.)
2. SOCIAL: Social issues, events, politics, culture, education, health, crime, protests, celebrations, or other non-infrastructure topics

For INFRASTRUCTURE articles, extract:
- A brief summary of the infrastructure issue (2-3 sentences)
- Severity level: Low (minor issues, maintenance), Medium (significant problems, delays), or High (safety hazards, collapses, major failures)
- Location mentioned: district, city, or area name (could be anywhere in India: Delhi, Mumbai, Kerala, etc.)
- Category: "infrastructure"

For SOCIAL articles, extract:
- A brief summary of the social issue or event (2-3 sentences)
- Severity level: Low (routine events, normal news), Medium (significant events, controversies), or High (critical events, emergencies, major incidents)
- Location mentioned: district, city, or area name (could be anywhere in India: Delhi, Mumbai, Kerala, etc.)
- Category: "social"

Article: {description}

Respond ONLY in valid JSON format (no markdown, no code blocks):
{{
    "summary": "brief summary here",
    "severity": "Low/Medium/High",
    "location": "location name or 'Not specified'",
    "category": "infrastructure" or "social"
}}"""

    openrouter_api_key = os.getenv("OPENROUTER_API_KEY")
    if not openrouter_api_key:
        raise HTTPException(
            status_code=500,
            detail="OPENROUTER_API_KEY not set in environment variables"
        )
    
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {openrouter_api_key}",
                    "Content-Type": "application/json",
                    "HTTP-Referer": "http://localhost:8000",
                    "X-Title": "Kerala Infrastructure Monitoring"
                },
                json={
                    "model": "x-ai/grok-4-fast",
                    "messages": [
                        {
                            "role": "user",
                            "content": prompt
                        }
                    ],
                    "temperature": 0.3,
                    "max_tokens": 500
                }
            )
            response.raise_for_status()
            
            # Log response for debugging
            try:
                data = response.json()
            except json.JSONDecodeError as e:
                # Log the raw response if JSON parsing fails
                raise HTTPException(
                    status_code=500,
                    detail=f"Invalid JSON response from API. Status: {response.status_code}, Response: {response.text[:500]}"
                )
            
            # Check if response has the expected structure
            if "choices" not in data or not data["choices"]:
                raise HTTPException(
                    status_code=500,
                    detail=f"Unexpected API response format: {str(data)[:500]}"
                )
            
            # Extract response content
            if "message" not in data["choices"][0] or "content" not in data["choices"][0]["message"]:
                raise HTTPException(
                    status_code=500,
                    detail=f"Missing content in API response: {str(data)[:500]}"
                )
            
            content = data["choices"][0]["message"]["content"]
            
            # Check if content is empty
            if not content or not content.strip():
                raise HTTPException(
                    status_code=500,
                    detail="Empty response from AI model"
                )
            
            # Extract and parse JSON from response
            try:
                result = extract_json_from_text(content)
            except ValueError as e:
                raise HTTPException(
                    status_code=500,
                    detail=f"Failed to extract JSON from AI response: {str(e)}. Response content: {content[:300]}"
                )
            
            # Validate and cache result
            if "summary" in result and "severity" in result and "location" in result and "category" in result:
                # Ensure category is valid
                category = result.get("category", "").lower()
                if category not in ["infrastructure", "social"]:
                    # Try to infer category from severity or summary
                    if result.get("severity") == "N/A" or "not an infrastructure" in result.get("summary", "").lower():
                        result["category"] = "social"
                    else:
                        result["category"] = "infrastructure"
                
                # Cache all results
                cache[cache_key] = result
                save_cache()
                return result
            else:
                # If category is missing, try to add it
                if "category" not in result:
                    if result.get("severity") == "N/A" or "not an infrastructure" in result.get("summary", "").lower():
                        result["category"] = "social"
                    else:
                        result["category"] = "infrastructure"
                    cache[cache_key] = result
                    save_cache()
                    return result
                raise ValueError("Invalid response format")
                
    except httpx.HTTPStatusError as e:
        # Handle HTTP errors with more details
        error_detail = f"API request failed with status {e.response.status_code}"
        try:
            error_data = e.response.json()
            if "error" in error_data:
                error_detail += f": {error_data['error'].get('message', str(error_data))}"
        except:
            error_detail += f": {e.response.text[:200]}"
        raise HTTPException(status_code=500, detail=error_detail)
    except httpx.HTTPError as e:
        raise HTTPException(status_code=500, detail=f"API request failed: {str(e)}")
    except HTTPException:
        # Re-raise HTTPExceptions as-is
        raise
    except json.JSONDecodeError as e:
        raise HTTPException(
            status_code=500, 
            detail=f"Failed to parse API response as JSON: {str(e)}. Content may be empty or malformed."
        )
    except Exception as e:
        raise HTTPException(
            status_code=500, 
            detail=f"Analysis failed: {str(e)}. Error type: {type(e).__name__}"
        )

@app.get("/")
async def root():
    return {"message": "India News Monitoring API", "feeds": [f["name"] for f in RSS_FEEDS]}

@app.get("/scrape")
async def scrape_rss(source: Optional[str] = None):
    """Fetch and parse RSS feeds. If source is specified, fetch only that feed."""
    try:
        items = []
        feeds_to_process = RSS_FEEDS
        
        # Filter by source if specified
        if source:
            feeds_to_process = [f for f in RSS_FEEDS if f["source"] == source]
            if not feeds_to_process:
                raise HTTPException(status_code=404, detail=f"RSS feed source '{source}' not found")
        
        # Fetch from all specified feeds
        for feed_config in feeds_to_process:
            try:
                entries = await fetch_rss_feed(feed_config["url"])
                
                for entry in entries:
                    pub_date = parse_date_from_entry(entry)
                    
                    item = RSSItem(
                        title=entry.title,
                        link=entry.link,
                        pubDate=pub_date,
                        description=entry.get("description", entry.get("summary", ""))
                    )
                    items.append(item)
                    
            except Exception as e:
                # Continue with other feeds if one fails
                print(f"Error processing feed {feed_config['name']}: {str(e)}")
                continue
        
        return {"items": items, "count": len(items), "sources": [f["source"] for f in feeds_to_process]}
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error parsing RSS feed: {str(e)}")

@app.post("/analyze")
async def analyze_article(request: AnalyzeRequest):
    """Analyze article description using Grok-Fast"""
    try:
        result = await analyze_with_grok(request.description)
        return AnalyzeResponse(**result)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")

def parse_date_from_entry(entry) -> str:
    """Extract and parse publication date from RSS entry"""
    pub_date = ""
    if hasattr(entry, 'published'):
        pub_date = entry.published
    elif hasattr(entry, 'pubDate'):
        pub_date = entry.pubDate
    
    if pub_date:
        try:
            # Use feedparser's parsed date if available (most reliable)
            if hasattr(entry, 'published_parsed') and entry.published_parsed:
                pub_date_parsed = datetime(*entry.published_parsed[:6])
                pub_date = pub_date_parsed.strftime("%Y-%m-%d")
            elif hasattr(entry, 'pubDate_parsed') and entry.pubDate_parsed:
                pub_date_parsed = datetime(*entry.pubDate_parsed[:6])
                pub_date = pub_date_parsed.strftime("%Y-%m-%d")
            else:
                # Fallback: parse the string date
                pub_date_parsed = date_parser.parse(pub_date)
                pub_date = pub_date_parsed.strftime("%Y-%m-%d")
        except Exception:
            pub_date = datetime.now().strftime("%Y-%m-%d")
    else:
        pub_date = datetime.now().strftime("%Y-%m-%d")
    
    return pub_date

@app.get("/news")
async def get_news(category: Optional[str] = None):
    """Get analyzed news items - both infrastructure and social issues from multiple RSS feeds"""
    try:
        news_items = []
        
        # Fetch from all RSS feeds
        for feed_config in RSS_FEEDS:
            try:
                entries = await fetch_rss_feed(feed_config["url"])
                
                for entry in entries:
                    description = entry.get("description", entry.get("summary", ""))
                    
                    if not description:
                        continue
                    
                    # Analyze article
                    try:
                        analysis = await analyze_with_grok(description)
                        # Ensure category is set (should be set by analyze_with_grok, but double-check)
                        if "category" not in analysis:
                            if analysis.get("severity") == "N/A":
                                analysis["category"] = "social"
                            else:
                                analysis["category"] = "infrastructure"
                    except Exception as e:
                        # Skip articles that fail analysis
                        continue
                    
                    # Filter by category if specified
                    if category and analysis.get("category", "").lower() != category.lower():
                        continue
                    
                    # Extract publication date
                    pub_date = parse_date_from_entry(entry)
                    
                    news_item = NewsItem(
                        title=entry.title,
                        summary=analysis["summary"],
                        severity=analysis["severity"],
                        location=analysis["location"],
                        link=entry.link,
                        pubDate=pub_date,
                        category=analysis.get("category", "infrastructure"),
                        source=feed_config["source"]
                    )
                    
                    news_items.append(news_item)
                    
            except Exception as e:
                # Continue with other feeds if one fails
                print(f"Error processing feed {feed_config['name']}: {str(e)}")
                continue
        
        return {"items": news_items, "count": len(news_items)}
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error processing news: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)




