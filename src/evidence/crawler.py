"""Web crawler for extracting evidence from HTML pages"""

import re
import json
import requests
import time
from typing import Optional
from bs4 import BeautifulSoup
from urllib.parse import urlparse
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from ..config import config
from ..models.schemas import CrawledEvidence


class WebCrawler:
    """Crawler for extracting structured evidence from web pages"""
    
    def __init__(self, timeout: int = None, user_agent: str = None):
        """
        Initialize web crawler
        
        Args:
            timeout: Request timeout in seconds
            user_agent: User agent string
        """
        self.timeout = timeout or config.CRAWL_TIMEOUT
        self.user_agent = user_agent or config.USER_AGENT
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': self.user_agent,
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate',
            'DNT': '1',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
        })
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((requests.exceptions.ConnectionError, requests.exceptions.Timeout)),
        reraise=True
    )
    def _fetch_with_retry(self, url: str) -> requests.Response:
        """Fetch URL with retry logic for connection errors"""
        return self.session.get(
            url,
            timeout=self.timeout,
            allow_redirects=True
        )
    
    def crawl(self, url: str) -> CrawledEvidence:
        """
        Crawl a URL and extract evidence
        
        Args:
            url: URL to crawl
            
        Returns:
            Crawled evidence object
        """
        original_url = url
        
        # Ensure URL has protocol
        if not url.startswith(('http://', 'https://')):
            url = f'https://{url}'
        
        try:
            # Perform request with redirect following and retry
            response = self._fetch_with_retry(url)
            
            # Check status code
            if response.status_code != 200:
                return CrawledEvidence(
                    url=url,
                    original_url=original_url,
                    status_code=response.status_code,
                    error=f"HTTP {response.status_code}",
                    evidence_quality="low"
                )
            
            # Extract redirect chain
            redirect_chain = [r.url for r in response.history]
            
            # Parse HTML
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # Truncate HTML content to 10KB to avoid excessive memory usage
            html_content = response.text[:10240] if response.text else None
            
            # Extract evidence
            evidence = CrawledEvidence(
                url=response.url,
                original_url=original_url,
                status_code=response.status_code,
                title=self._extract_title(soup),
                meta_description=self._extract_meta_description(soup),
                headings=self._extract_headings(soup),
                social_links=self._extract_social_links(soup),
                schema_types=self._extract_schema_types(soup),
                parent_brand_hint=self._detect_parent_brand_hint(soup),
                redirect_chain=redirect_chain,
                evidence_quality="high",
                html_content=html_content
            )
            
            return evidence
        
        except requests.exceptions.Timeout:
            print(f"      ⚠️  Crawl timeout after retries: {url}")
            return CrawledEvidence(
                url=url,
                original_url=original_url,
                error="Request timeout (after 3 retries)",
                evidence_quality="low"
            )
        
        except requests.exceptions.ConnectionError:
            print(f"      ⚠️  Crawl connection error after retries: {url}")
            return CrawledEvidence(
                url=url,
                original_url=original_url,
                error="Connection error (after 3 retries)",
                evidence_quality="low"
            )
        
        except Exception as e:
            print(f"      ⚠️  Crawl error: {url} - {str(e)}")
            return CrawledEvidence(
                url=url,
                original_url=original_url,
                error=str(e),
                evidence_quality="low"
            )
    
    def _extract_title(self, soup: BeautifulSoup) -> Optional[str]:
        """Extract page title"""
        if soup.title and soup.title.string:
            return soup.title.string.strip()
        return None
    
    def _extract_meta_description(self, soup: BeautifulSoup) -> Optional[str]:
        """Extract meta description"""
        meta = soup.find('meta', attrs={'name': 'description'})
        if not meta:
            meta = soup.find('meta', attrs={'property': 'og:description'})
        
        if meta and meta.get('content'):
            return meta['content'].strip()
        
        return None
    
    def _extract_headings(self, soup: BeautifulSoup, max_headings: int = 10) -> list:
        """Extract H1 and H2 headings"""
        headings = []
        
        for tag in soup.find_all(['h1', 'h2']):
            text = tag.get_text().strip()
            if text and len(text) < 200:  # Reasonable heading length
                headings.append(text)
        
        return headings[:max_headings]
    
    def _extract_social_links(self, soup: BeautifulSoup) -> list:
        """Extract social media links"""
        social_domains = [
            'instagram.com', 'facebook.com', 'twitter.com', 'x.com',
            'linkedin.com', 'tiktok.com', 'youtube.com', 'pinterest.com'
        ]
        
        social_links = []
        
        for link in soup.find_all('a', href=True):
            href = link['href'].lower()
            for domain in social_domains:
                if domain in href and href not in social_links:
                    social_links.append(href)
                    break
        
        return social_links[:10]  # Limit to 10 social links
    
    def _extract_schema_types(self, soup: BeautifulSoup) -> list:
        """Extract Schema.org types from JSON-LD"""
        schema_types = []
        
        for script in soup.find_all('script', type='application/ld+json'):
            try:
                text = script.string
                if not text:
                    continue
                
                data = json.loads(text)
                
                # Handle single object or array
                if isinstance(data, dict):
                    data = [data]
                elif not isinstance(data, list):
                    continue
                
                # Extract @type from each object
                for item in data:
                    if isinstance(item, dict) and '@type' in item:
                        schema_type = item['@type']
                        if isinstance(schema_type, str):
                            schema_types.append(schema_type)
                        elif isinstance(schema_type, list):
                            schema_types.extend(schema_type)
            
            except json.JSONDecodeError:
                continue
            except Exception:
                continue
        
        # Remove duplicates
        return list(set(schema_types))
    
    def _detect_parent_brand_hint(self, soup: BeautifulSoup) -> bool:
        """Detect if page mentions parent brand or subsidiary relationship"""
        # Check footer
        footer = soup.find('footer')
        if footer:
            footer_text = footer.get_text().lower()
            parent_keywords = [
                'subsidiary of', 'part of', 'owned by', 'a brand of',
                'family of brands', 'parent company', 'operated by'
            ]
            
            for keyword in parent_keywords:
                if keyword in footer_text:
                    return True
        
        # Check meta tags
        for meta in soup.find_all('meta'):
            content = meta.get('content', '').lower()
            if any(keyword in content for keyword in ['subsidiary', 'parent company']):
                return True
        
        return False


