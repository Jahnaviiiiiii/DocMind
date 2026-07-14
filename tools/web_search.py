import os
from tavily import TavilyClient

class WebSearchError(Exception):
    """Custom exception raised when web search fails."""
    pass

def search_web(query):
    """
    Searches the web using Tavily Client.
    Handles missing api key and API call failures gracefully.
    """
    api_key = os.getenv("TAVILY_API_KEY")
    if not api_key:
        raise WebSearchError("Tavily API key is missing. Please configure 'TAVILY_API_KEY' in your .env file.")
        
    try:
        client = TavilyClient(api_key=api_key)
        results = client.search(
            query=query,
            max_results=5
        )
        return results
    except Exception as e:
        err_msg = str(e)
        if "unauthorized" in err_msg.lower() or "api key" in err_msg.lower() or "invalid" in err_msg.lower():
            raise WebSearchError("Invalid Tavily API key. Please check your credentials.")
        raise WebSearchError(f"Web search service error: {err_msg}")
