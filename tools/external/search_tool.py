"""
tools/external/search_tool.py — Web search via Tavily API
Used to look up product info, troubleshooting guides, or general queries.
"""

import os
import json
import urllib.request
import urllib.parse
from strands import tool


def _j(data) -> str:
    return json.dumps(data, indent=2)


@tool
def web_search(query: str, max_results: int = 3) -> str:
    """
    Search the web for product information, troubleshooting help,
    or any question that requires current external knowledge.

    Args:
        query:       Search query string
        max_results: Number of results to return (1-5, default 3)

    Returns:
        JSON with search results including titles, URLs, and snippets
    """
    api_key = os.environ.get("TAVILY_API_KEY", "")
    if not api_key:
        return _j({"error": "TAVILY_API_KEY not configured."})

    max_results = max(1, min(5, max_results))

    try:
        payload = json.dumps({
            "api_key":     api_key,
            "query":       query,
            "max_results": max_results,
            "search_depth": "basic",
            "include_answer": True,
        }).encode("utf-8")

        req = urllib.request.Request(
            "https://api.tavily.com/search",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read())

        results = [
            {
                "title":   r.get("title", ""),
                "url":     r.get("url", ""),
                "snippet": r.get("content", "")[:300],
            }
            for r in data.get("results", [])
        ]
        return _j({
            "query":   query,
            "answer":  data.get("answer", ""),
            "results": results,
        })
    except Exception as exc:
        return _j({"error": f"Search failed: {str(exc)}"})
