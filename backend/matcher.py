"""
Shazam Clone - Matching Algorithm
=================================

Implements the matching algorithm that compares query fingerprints
against the database to identify songs.

The key insight is temporal alignment: if multiple hashes match with
a consistent time offset, it's a strong match.
"""

from typing import List, Tuple, Dict, Optional
from collections import defaultdict
from dataclasses import dataclass
from database import get_database, Song


@dataclass
class MatchResult:
    """Represents a song match result."""
    song: Song
    confidence: float  # 0-100
    match_count: int
    offset: int  # Time offset in the original song
    
    def to_dict(self) -> Dict:
        return {
            "song": self.song.to_dict(),
            "confidence": round(self.confidence, 2),
            "match_count": self.match_count,
            "offset_seconds": self.offset * 0.1  # Convert frames to approx seconds
        }


class Matcher:
    """
    Matches query fingerprints against the database.
    
    Algorithm:
    1. Look up all query hashes in the database
    2. For each matching hash, calculate offset difference
    3. Group by song_id and find the most common offset
    4. Song with highest count of aligned hashes wins
    """
    
    # Minimum number of aligned matches to consider a valid match
    MIN_MATCHES = 3  # Lowered from 5 for better sensitivity
    
    # Minimum confidence score (0-100)
    MIN_CONFIDENCE = 5.0  # Lowered from 10 for better sensitivity
    
    def __init__(self):
        self.db = get_database()
    
    def match(self, query_fingerprints: List[Tuple[str, int]]) -> Optional[MatchResult]:
        """
        Find the best matching song for query fingerprints.
        
        Args:
            query_fingerprints: List of (hash, time_offset) from query audio
            
        Returns:
            MatchResult if a match is found, None otherwise
        """
        if not query_fingerprints:
            return None
        
        # Extract hashes for database lookup
        # A hash can appear multiple times with different offsets
        query_hashes = list(set(fp[0] for fp in query_fingerprints))
        
        # Map hash to list of offsets (a hash can appear multiple times)
        query_hash_to_offsets: Dict[str, List[int]] = defaultdict(list)
        for hash_val, offset in query_fingerprints:
            query_hash_to_offsets[hash_val].append(int(offset))
        
        # Find all matches in database
        db_matches = self.db.find_matches(query_hashes)
        
        if not db_matches:
            return None
        
        # Group matches by song and calculate offset histogram
        # offset_diff = db_time - query_time (should be constant for correct match)
        song_offsets: Dict[int, List[int]] = defaultdict(list)
        
        for song_id, hash_val, db_offset in db_matches:
            # For each query offset with this hash, calculate the difference
            for query_offset in query_hash_to_offsets.get(hash_val, []):
                offset_diff = int(db_offset) - int(query_offset)
                song_offsets[song_id].append(offset_diff)
        
        # Find best match per song (most common offset)
        best_matches: List[Tuple[int, int, int]] = []  # (song_id, count, offset)
        
        for song_id, offsets in song_offsets.items():
            # Create histogram of offsets
            offset_counts = defaultdict(int)
            for off in offsets:
                # Group similar offsets (within 5 frames tolerance)
                binned_offset = off // 5 * 5
                offset_counts[binned_offset] += 1
            
            # Find peak of histogram
            if offset_counts:
                best_offset = max(offset_counts, key=offset_counts.get)
                best_count = offset_counts[best_offset]
                best_matches.append((song_id, best_count, best_offset))
        
        if not best_matches:
            return None
        
        # Sort by match count (descending)
        best_matches.sort(key=lambda x: x[1], reverse=True)
        
        # Get the best match
        best_song_id, match_count, offset = best_matches[0]
        
        # Check minimum match threshold
        if match_count < self.MIN_MATCHES:
            return None
        
        # Calculate confidence score
        # Based on: match count relative to query fingerprints
        confidence = min(100.0, (match_count / len(query_fingerprints)) * 200)
        
        if confidence < self.MIN_CONFIDENCE:
            return None
        
        # Get song details
        song = self.db.get_song(best_song_id)
        
        if not song:
            return None
        
        return MatchResult(
            song=song,
            confidence=confidence,
            match_count=match_count,
            offset=offset
        )
    
    def match_top_n(self, query_fingerprints: List[Tuple[str, int]], 
                    n: int = 5) -> List[MatchResult]:
        """
        Find the top N matching songs.
        
        Args:
            query_fingerprints: List of (hash, time_offset) from query audio
            n: Number of results to return
            
        Returns:
            List of MatchResult objects, sorted by confidence
        """
        if not query_fingerprints:
            return []
        
        # Extract hashes
        query_hashes = list(set(fp[0] for fp in query_fingerprints))
        
        # Map hash to list of offsets
        query_hash_to_offsets: Dict[str, List[int]] = defaultdict(list)
        for hash_val, offset in query_fingerprints:
            query_hash_to_offsets[hash_val].append(int(offset))
        
        # Find matches
        db_matches = self.db.find_matches(query_hashes)
        
        if not db_matches:
            return []
        
        # Group by song
        song_offsets: Dict[int, List[int]] = defaultdict(list)
        
        for song_id, hash_val, db_offset in db_matches:
            for query_offset in query_hash_to_offsets.get(hash_val, []):
                offset_diff = int(db_offset) - int(query_offset)
                song_offsets[song_id].append(offset_diff)
        
        # Calculate scores for each song
        results = []
        
        for song_id, offsets in song_offsets.items():
            offset_counts = defaultdict(int)
            for off in offsets:
                binned_offset = off // 5 * 5
                offset_counts[binned_offset] += 1
            
            if offset_counts:
                best_offset = max(offset_counts, key=offset_counts.get)
                best_count = offset_counts[best_offset]
                
                if best_count >= self.MIN_MATCHES:
                    confidence = min(100.0, (best_count / len(query_fingerprints)) * 200)
                    
                    if confidence >= self.MIN_CONFIDENCE:
                        song = self.db.get_song(song_id)
                        if song:
                            results.append(MatchResult(
                                song=song,
                                confidence=confidence,
                                match_count=best_count,
                                offset=best_offset
                            ))
        
        # Sort by confidence and return top N
        results.sort(key=lambda x: x.confidence, reverse=True)
        return results[:n]


# Module-level matcher instance
_matcher = None

def get_matcher() -> Matcher:
    """Get the matcher singleton instance."""
    global _matcher
    if _matcher is None:
        _matcher = Matcher()
    return _matcher
