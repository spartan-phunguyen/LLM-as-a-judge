"""Evidence extraction modules"""

from .normalizer import BrandNormalizer
from .search import SearchClient
from .crawler import WebCrawler

__all__ = ["BrandNormalizer", "SearchClient", "WebCrawler"]


