import os
from typing import List, Optional
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup
from fastapi import FastAPI, HTTPException, Query
from requests import RequestException

app = FastAPI(
    title="Business Website Finder API",
    description="Find official website by business name using DuckDuckGo",
    version="2.1.0",
)

BLACKLIST = {
    "linkedin.com",
    "facebook.com",
    "instagram.com",
    "twitter.com",
    "youtube.com",
    "wikipedia.org",
    "glassdoor.com",
    "indeed.com",
}

DUCKDUCKGO_URL = "https://html.duckduckgo.com/html/"
REQUEST_TIMEOUT = float(os.getenv("REQUEST_TIMEOUT", "10"))
MAX_RESULTS = int(os.getenv("MAX_RESULTS", "10"))


def is_valid_site(url: str) -> bool:
    domain = urlparse(url).netloc.lower()
    if not domain:
        return False
    return not any(bad in domain for bad in BLACKLIST)


def search_duckduckgo(query: str, max_results: int = MAX_RESULTS) -> List[str]:
    headers = {"User-Agent": "Mozilla/5.0"}
    params = {"q": query}

    try:
        response = requests.post(
            DUCKDUCKGO_URL,
            data=params,
            headers=headers,
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()
    except RequestException as exc:
        raise HTTPException(status_code=502, detail="Upstream search provider unavailable") from exc

    soup = BeautifulSoup(response.text, "html.parser")
    results: List[str] = []

    for link in soup.select("a.result__a"):
        href = link.get("href")
        if href and href.startswith("http"):
            results.append(href)
            if len(results) >= max_results:
                break

    return results


@app.get("/", tags=["health"])
def root() -> dict:
    return {"status": "ok", "service": "business-website-finder"}


@app.get("/health", tags=["health"])
def health() -> dict:
    return {"status": "healthy"}


@app.get("/find-website", tags=["search"])
def find_website(
    business_name: str = Query(..., min_length=2, max_length=120, description="Business name to search"),
) -> dict:
    query = f"{business_name.strip()} official website"
    results = search_duckduckgo(query)

    official_site: Optional[str] = next((url for url in results if is_valid_site(url)), None)

    return {
        "business_name": business_name,
        "official_website": official_site,
        "searched_results_count": len(results),
    }
