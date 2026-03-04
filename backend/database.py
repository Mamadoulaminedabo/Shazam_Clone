"""
Shazam Clone - Database Module
==============================

Handles storage and retrieval of audio fingerprints and song metadata.
Uses SQLite for development, can be switched to PostgreSQL for production.
"""

import sqlite3
from pathlib import Path
from typing import List, Tuple, Optional, Dict
from dataclasses import dataclass
from datetime import datetime
import json

# Database file path
DB_PATH = Path(__file__).parent.parent / "shazam_clone.db"


@dataclass
class Song:
    """Represents a song in the database."""
    id: Optional[int]
    title: str
    artist: str
    album: Optional[str]
    duration: float  # seconds
    file_path: str
    artwork_url: Optional[str]
    created_at: Optional[datetime] = None
    
    def to_dict(self) -> Dict:
        return {
            "id": self.id,
            "title": self.title,
            "artist": self.artist,
            "album": self.album,
            "duration": self.duration,
            "file_path": self.file_path,
            "artwork_url": self.artwork_url,
            "created_at": self.created_at.isoformat() if self.created_at else None
        }


class Database:
    """Database manager for fingerprints and songs."""
    
    def __init__(self, db_path: str = None):
        """Initialize database connection."""
        self.db_path = db_path or str(DB_PATH)
        self._init_db()
    
    def _get_connection(self) -> sqlite3.Connection:
        """Get database connection with row factory."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn
    
    def _init_db(self):
        """Initialize database schema."""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        # Songs table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS songs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                artist TEXT NOT NULL,
                album TEXT,
                duration REAL NOT NULL,
                file_path TEXT NOT NULL UNIQUE,
                artwork_url TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Fingerprints table - optimized for fast lookup
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS fingerprints (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                song_id INTEGER NOT NULL,
                hash TEXT NOT NULL,
                time_offset INTEGER NOT NULL,
                FOREIGN KEY (song_id) REFERENCES songs(id) ON DELETE CASCADE
            )
        """)
        
        # Index on hash for fast lookups
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_fingerprint_hash 
            ON fingerprints(hash)
        """)
        
        # Index on song_id for cascade deletes
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_fingerprint_song 
            ON fingerprints(song_id)
        """)
        
        conn.commit()
        conn.close()
    
    # ========================================================================
    # SONG OPERATIONS
    # ========================================================================
    
    def add_song(self, song: Song) -> int:
        """
        Add a new song to the database.
        
        Args:
            song: Song object with metadata
            
        Returns:
            The ID of the newly inserted song
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO songs (title, artist, album, duration, file_path, artwork_url)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (song.title, song.artist, song.album, song.duration, 
              song.file_path, song.artwork_url))
        
        song_id = cursor.lastrowid
        conn.commit()
        conn.close()
        
        return song_id
    
    def get_song(self, song_id: int) -> Optional[Song]:
        """Get a song by ID."""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM songs WHERE id = ?", (song_id,))
        row = cursor.fetchone()
        conn.close()
        
        if row:
            return Song(
                id=row['id'],
                title=row['title'],
                artist=row['artist'],
                album=row['album'],
                duration=row['duration'],
                file_path=row['file_path'],
                artwork_url=row['artwork_url'],
                created_at=datetime.fromisoformat(row['created_at']) if row['created_at'] else None
            )
        return None
    
    def get_all_songs(self) -> List[Song]:
        """Get all songs in the database."""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM songs ORDER BY artist, title")
        rows = cursor.fetchall()
        conn.close()
        
        return [
            Song(
                id=row['id'],
                title=row['title'],
                artist=row['artist'],
                album=row['album'],
                duration=row['duration'],
                file_path=row['file_path'],
                artwork_url=row['artwork_url'],
                created_at=datetime.fromisoformat(row['created_at']) if row['created_at'] else None
            )
            for row in rows
        ]
    
    def delete_song(self, song_id: int) -> bool:
        """Delete a song and its fingerprints."""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute("DELETE FROM songs WHERE id = ?", (song_id,))
        deleted = cursor.rowcount > 0
        
        conn.commit()
        conn.close()
        
        return deleted
    
    def song_exists(self, file_path: str) -> bool:
        """Check if a song with the given file path exists."""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute("SELECT 1 FROM songs WHERE file_path = ?", (file_path,))
        exists = cursor.fetchone() is not None
        conn.close()
        
        return exists
    
    # ========================================================================
    # FINGERPRINT OPERATIONS
    # ========================================================================
    
    def add_fingerprints(self, song_id: int, fingerprints: List[Tuple[str, int]]):
        """
        Add fingerprints for a song.
        
        Args:
            song_id: ID of the song
            fingerprints: List of (hash, time_offset) tuples
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        # Batch insert for performance
        # Convert time_offset to Python int to avoid numpy.int64 being stored as bytes
        cursor.executemany(
            "INSERT INTO fingerprints (song_id, hash, time_offset) VALUES (?, ?, ?)",
            [(song_id, str(h), int(t)) for h, t in fingerprints]
        )
        
        conn.commit()
        conn.close()
    
    def find_matches(self, hashes: List[str]) -> List[Tuple[int, str, int]]:
        """
        Find all fingerprint matches for a list of hashes.
        
        Args:
            hashes: List of hash strings to search for
            
        Returns:
            List of (song_id, hash, time_offset) tuples
        """
        if not hashes:
            return []
        
        conn = self._get_connection()
        cursor = conn.cursor()
        
        # Use parameterized query with IN clause
        placeholders = ','.join('?' * len(hashes))
        cursor.execute(f"""
            SELECT song_id, hash, time_offset 
            FROM fingerprints 
            WHERE hash IN ({placeholders})
        """, hashes)
        
        def parse_offset(offset):
            """Parse offset from either int or bytes."""
            if isinstance(offset, bytes):
                import struct
                return struct.unpack('<q', offset)[0]  # little-endian int64
            return int(offset)
        
        matches = [(row['song_id'], row['hash'], parse_offset(row['time_offset'])) 
                   for row in cursor.fetchall()]
        
        conn.close()
        return matches
    
    def get_fingerprint_count(self, song_id: int = None) -> int:
        """Get count of fingerprints, optionally for a specific song."""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        if song_id:
            cursor.execute(
                "SELECT COUNT(*) as count FROM fingerprints WHERE song_id = ?", 
                (song_id,)
            )
        else:
            cursor.execute("SELECT COUNT(*) as count FROM fingerprints")
        
        count = cursor.fetchone()['count']
        conn.close()
        
        return count
    
    # ========================================================================
    # STATISTICS
    # ========================================================================
    
    def get_stats(self) -> Dict:
        """Get database statistics."""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute("SELECT COUNT(*) as count FROM songs")
        song_count = cursor.fetchone()['count']
        
        cursor.execute("SELECT COUNT(*) as count FROM fingerprints")
        fingerprint_count = cursor.fetchone()['count']
        
        cursor.execute("SELECT COUNT(DISTINCT hash) as count FROM fingerprints")
        unique_hashes = cursor.fetchone()['count']
        
        conn.close()
        
        return {
            "songs": song_count,
            "fingerprints": fingerprint_count,
            "unique_hashes": unique_hashes,
            "avg_fingerprints_per_song": fingerprint_count / song_count if song_count > 0 else 0
        }


# Singleton instance
_db_instance = None

def get_database() -> Database:
    """Get the database singleton instance."""
    global _db_instance
    if _db_instance is None:
        _db_instance = Database()
    return _db_instance
