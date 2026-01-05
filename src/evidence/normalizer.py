"""Brand name normalization and alias generation"""

import re
from typing import List, Optional


class BrandNormalizer:
    """Normalizes brand names and generates aliases"""
    
    # Common food/CPG categories
    CATEGORY_KEYWORDS = {
        "food": ["bar", "snack", "protein", "nutrition", "food", "cookie", "energy"],
        "beverage": ["drink", "coffee", "tea", "water", "juice"],
        "supplement": ["vitamin", "supplement", "protein", "nutrition"],
    }
    
    @staticmethod
    def normalize(brand: str) -> str:
        """
        Normalize brand name to canonical form
        
        Args:
            brand: Original brand name
            
        Returns:
            Normalized brand name
        """
        # Convert to lowercase
        normalized = brand.lower().strip()
        
        # Remove extra whitespace
        normalized = re.sub(r'\s+', ' ', normalized)
        
        return normalized
    
    @staticmethod
    def generate_aliases(brand: str) -> List[str]:
        """
        Generate common aliases for a brand name
        
        Args:
            brand: Original brand name
            
        Returns:
            List of brand aliases
        """
        aliases = []
        normalized = BrandNormalizer.normalize(brand)
        
        # Add the normalized version
        aliases.append(normalized)
        
        # Remove special characters version
        no_special = re.sub(r'[^\w\s]', '', brand).strip()
        if no_special.lower() != normalized:
            aliases.append(no_special.lower())
        
        # Remove common suffixes like "Bar", "Brands", "Inc", etc.
        suffixes = [
            r'\s+bar$', r'\s+bars$', r'\s+brand$', r'\s+brands$',
            r'\s+inc\.?$', r'\s+llc$', r'\s+ltd\.?$', r'\s+co\.?$',
            r'\s+company$', r'\s+corporation$', r'\s+corp\.?$'
        ]
        
        for suffix in suffixes:
            without_suffix = re.sub(suffix, '', normalized, flags=re.IGNORECASE)
            if without_suffix != normalized and without_suffix not in aliases:
                aliases.append(without_suffix.strip())
        
        # Add version with "the" removed
        if normalized.startswith('the '):
            aliases.append(normalized[4:])
        
        # Add original case version
        if brand.lower() not in aliases:
            aliases.append(brand)
        
        # Remove duplicates while preserving order
        seen = set()
        unique_aliases = []
        for alias in aliases:
            if alias and alias not in seen:
                seen.add(alias)
                unique_aliases.append(alias)
        
        return unique_aliases
    
    @staticmethod
    def infer_category(brand: str) -> Optional[str]:
        """
        Infer product category from brand name
        
        Args:
            brand: Brand name
            
        Returns:
            Inferred category or None
        """
        brand_lower = brand.lower()
        
        for category, keywords in BrandNormalizer.CATEGORY_KEYWORDS.items():
            for keyword in keywords:
                if keyword in brand_lower:
                    return category
        
        return None
    
    @staticmethod
    def extract_domain_from_url(url: str) -> str:
        """
        Extract domain from URL
        
        Args:
            url: Full URL
            
        Returns:
            Extracted domain
        """
        # Remove protocol
        domain = re.sub(r'^https?://', '', url)
        
        # Remove www prefix
        domain = re.sub(r'^www\.', '', domain)
        
        # Remove path and query
        domain = domain.split('/')[0]
        domain = domain.split('?')[0]
        
        return domain.lower()
    
    @staticmethod
    def clean_url(url: str) -> str:
        """
        Clean URL by removing query parameters and tracking codes
        
        Args:
            url: URL with potential query parameters
            
        Returns:
            Cleaned URL without query parameters
        """
        if not url:
            return url
        
        # Remove query parameters (everything after ?)
        if '?' in url:
            url = url.split('?')[0]
        
        # Remove fragment (everything after #)
        if '#' in url:
            url = url.split('#')[0]
        
        # Remove trailing slash
        url = url.rstrip('/')
        
        return url


