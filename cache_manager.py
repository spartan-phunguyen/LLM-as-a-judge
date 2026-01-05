#!/usr/bin/env python3
"""
Cache Manager Utility

Manage search result cache for the LLM-as-a-Judge system.
"""

import json
import argparse
from pathlib import Path
from datetime import datetime
from typing import Dict, List


class CacheManager:
    """Manage search result cache"""
    
    def __init__(self, cache_dir: str = ".cache/search"):
        self.cache_dir = Path(cache_dir)
    
    def list_cache(self) -> List[Dict]:
        """List all cached entries from subdirectories"""
        if not self.cache_dir.exists():
            return []
        
        entries = []
        
        # Scan subdirectories (e.g., .cache/search/5/, .cache/search/10/)
        for subdir in self.cache_dir.iterdir():
            if not subdir.is_dir():
                continue
            
            # Subdirectory name is the max_results value
            max_results = subdir.name
            
            for cache_file in subdir.glob("*.json"):
                try:
                    with open(cache_file, 'r') as f:
                        data = json.load(f)
                    
                    cached_at = datetime.fromisoformat(data['cached_at'])
                    age_days = (datetime.now() - cached_at).days
                    
                    entries.append({
                        'file': cache_file.name,
                        'query': data['query'],
                        'max_results': max_results,
                        'results_count': len(data['results']),
                        'cached_at': cached_at.strftime('%Y-%m-%d %H:%M:%S'),
                        'age_days': age_days
                    })
                except Exception as e:
                    continue
        
        return sorted(entries, key=lambda x: x['age_days'])
    
    def clear_cache(self, older_than_days: int = None):
        """Clear cache entries from subdirectories"""
        if not self.cache_dir.exists():
            print("No cache directory found")
            return
        
        removed_count = 0
        
        # Scan subdirectories
        for subdir in self.cache_dir.iterdir():
            if not subdir.is_dir():
                continue
            
            for cache_file in subdir.glob("*.json"):
                try:
                    if older_than_days is not None:
                        with open(cache_file, 'r') as f:
                            data = json.load(f)
                        
                        cached_at = datetime.fromisoformat(data['cached_at'])
                        age_days = (datetime.now() - cached_at).days
                        
                        if age_days < older_than_days:
                            continue
                    
                    cache_file.unlink()
                    removed_count += 1
                except Exception:
                    continue
        
        print(f"Removed {removed_count} cache entries")
    
    def stats(self) -> Dict:
        """Get cache statistics"""
        entries = self.list_cache()
        
        if not entries:
            return {
                'total_entries': 0,
                'total_size_mb': 0,
                'oldest_days': 0,
                'newest_days': 0
            }
        
        # Calculate total size from all subdirectories
        total_size = 0
        if self.cache_dir.exists():
            for subdir in self.cache_dir.iterdir():
                if subdir.is_dir():
                    total_size += sum(f.stat().st_size for f in subdir.glob("*.json"))
        
        return {
            'total_entries': len(entries),
            'total_size_mb': round(total_size / (1024 * 1024), 2),
            'oldest_days': max(e['age_days'] for e in entries),
            'newest_days': min(e['age_days'] for e in entries)
        }


def main():
    parser = argparse.ArgumentParser(
        description="Manage search result cache"
    )
    
    subparsers = parser.add_subparsers(dest='command', help='Command')
    
    # List command
    subparsers.add_parser('list', help='List cached entries')
    
    # Clear command
    clear_parser = subparsers.add_parser('clear', help='Clear cache')
    clear_parser.add_argument(
        '--older-than',
        type=int,
        metavar='DAYS',
        help='Only clear entries older than N days'
    )
    
    # Stats command
    subparsers.add_parser('stats', help='Show cache statistics')
    
    args = parser.parse_args()
    
    manager = CacheManager()
    
    if args.command == 'list':
        entries = manager.list_cache()
        
        if not entries:
            print("Cache is empty")
            return
        
        print(f"{'Query':<30} {'Max':<5} {'Results':<10} {'Age (days)':<12} {'Cached At':<20}")
        print("-" * 85)
        
        for entry in entries:
            print(f"{entry['query']:<30} {str(entry['max_results']):<5} {entry['results_count']:<10} {entry['age_days']:<12} {entry['cached_at']:<20}")
        
        print(f"\nTotal: {len(entries)} entries")
    
    elif args.command == 'clear':
        if args.older_than:
            confirm = input(f"Clear cache entries older than {args.older_than} days? (y/n): ")
        else:
            confirm = input("Clear ALL cache entries? (y/n): ")
        
        if confirm.lower() == 'y':
            manager.clear_cache(older_than_days=args.older_than)
        else:
            print("Cancelled")
    
    elif args.command == 'stats':
        stats = manager.stats()
        
        print("Cache Statistics")
        print("-" * 40)
        print(f"Total entries: {stats['total_entries']}")
        print(f"Total size: {stats['total_size_mb']} MB")
        
        if stats['total_entries'] > 0:
            print(f"Oldest entry: {stats['oldest_days']} days")
            print(f"Newest entry: {stats['newest_days']} days")
    
    else:
        parser.print_help()


if __name__ == "__main__":
    main()

