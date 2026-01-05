"""Google Search API client using SerpAPI with caching support"""

import json
import hashlib
from pathlib import Path
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
from serpapi import GoogleSearch

from ..config import config
from ..models.schemas import SearchResult
from .normalizer import BrandNormalizer


class SearchClient:
    """Client for performing Google searches via SerpAPI with caching support"""
    
    def __init__(self, api_key: Optional[str] = None, use_cache: bool = None):
        """
        Initialize search client
        
        Args:
            api_key: SerpAPI key (defaults to config)
            use_cache: Enable caching (defaults to config)
        """
        self.api_key = api_key or config.SERPAPI_KEY
        if not self.api_key:
            raise ValueError("SERPAPI_KEY not configured")
        
        self.use_cache = use_cache if use_cache is not None else config.ENABLE_SEARCH_CACHE
        self.cache_dir = Path(".cache/search")
        
        if self.use_cache:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
    
    def _get_cache_key(self, query: str) -> str:
        """Generate cache key from query"""
        return hashlib.md5(query.lower().encode()).hexdigest()
    
    def _get_cache_path(self, cache_key: str, max_results: int = None) -> Path:
        """Get cache file path in subdirectory by max_results"""
        max_results = max_results or config.MAX_SEARCH_RESULTS
        subdir = self.cache_dir / str(max_results)
        subdir.mkdir(parents=True, exist_ok=True)
        return subdir / f"{cache_key}.json"
    
    def _load_from_cache(self, query: str, max_results: int = None) -> Optional[List[SearchResult]]:
        """Load search results from cache if valid"""
        if not self.use_cache:
            return None
        
        cache_key = self._get_cache_key(query)
        cache_path = self._get_cache_path(cache_key, max_results)
        
        if not cache_path.exists():
            return None
        
        try:
            with open(cache_path, 'r') as f:
                cache_data = json.load(f)
            
            # Check expiry
            cached_at = datetime.fromisoformat(cache_data['cached_at'])
            expiry_date = cached_at + timedelta(days=config.CACHE_EXPIRY_DAYS)
            
            if datetime.now() > expiry_date:
                # Cache expired
                cache_path.unlink()
                return None
            
            # Convert back to SearchResult objects
            search_results = [
                SearchResult(**result) for result in cache_data['results']
            ]
            
            print(f"    💾 Loaded {len(search_results)} results from cache (age: {(datetime.now() - cached_at).days} days)")
            return search_results
        
        except Exception as e:
            # If cache is corrupted, delete it
            if cache_path.exists():
                cache_path.unlink()
            return None
    
    def _save_to_cache(self, query: str, results: List[SearchResult], max_results: int = None):
        """Save search results to cache"""
        if not self.use_cache:
            return
        
        cache_key = self._get_cache_key(query)
        cache_path = self._get_cache_path(cache_key, max_results)
        
        try:
            cache_data = {
                'query': query,
                'max_results': max_results or config.MAX_SEARCH_RESULTS,
                'cached_at': datetime.now().isoformat(),
                'results': [result.model_dump() for result in results]
            }
            
            with open(cache_path, 'w') as f:
                json.dump(cache_data, f, indent=2)
            
            print(f"    💾 Cached {len(results)} search results")
        
        except Exception as e:
            print(f"    ⚠️  Failed to cache results: {str(e)}")
    
    def search_brand(self, brand: str, max_results: int = None) -> List[SearchResult]:
        """
        Search for a brand on Google (with caching)
        
        Args:
            brand: Brand name to search
            max_results: Maximum number of results (defaults to config)
            
        Returns:
            List of search results
        """
        max_results = max_results or config.MAX_SEARCH_RESULTS
        
        # Check cache first (with max_results awareness)
        cached_results = self._load_from_cache(brand, max_results)
        if cached_results is not None:
            return cached_results
        
        try:
            # Perform search
            search = GoogleSearch({
                "q": brand,
                "api_key": self.api_key,
                "num": max_results,
                "hl": "en",
                "gl": "us",
            })
            
            results = search.get_dict()
            
            # Extract organic results
            organic_results = results.get("organic_results", [])
            
            # Convert to SearchResult objects
            search_results = []
            for idx, result in enumerate(organic_results[:max_results]):
                url = result.get("link", "")
                if not url:
                    continue
                
                search_result = SearchResult(
                    position=idx + 1,
                    title=result.get("title", ""),
                    url=url,
                    domain=BrandNormalizer.extract_domain_from_url(url),
                    snippet=result.get("snippet", "")
                )
                search_results.append(search_result)
            
            # Save to cache (with max_results)
            self._save_to_cache(brand, search_results, max_results)
            
            return search_results
        
        except Exception as e:
            print(f"⚠️  Search error for '{brand}': {str(e)}")
            return []
    
    def search_brand_with_category(
        self,
        brand: str,
        category: Optional[str] = None,
        max_results: int = None
    ) -> List[SearchResult]:
        """
        Search for a brand with category context
        
        Args:
            brand: Brand name to search
            category: Product category for context
            max_results: Maximum number of results
            
        Returns:
            List of search results
        """
        query = brand
        if category:
            query = f"{brand} {category}"
        
        return self.search_brand(query, max_results)


