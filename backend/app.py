"""
Shazam Clone - Flask API
========================

REST API for the Shazam Clone application.
Provides endpoints for:
- Recording and identifying audio
- Managing the music library
- Viewing statistics
"""

from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import os
import tempfile
import base64
from pathlib import Path

from fingerprint import fingerprint_audio, fingerprint_audio_bytes, get_audio_duration
from database import get_database, Song
from matcher import get_matcher

# Initialize Flask app
app = Flask(__name__, static_folder='../frontend', static_url_path='')
CORS(app)

# Configuration
MUSIC_LIBRARY_PATH = Path(__file__).parent.parent / "music_library"
MUSIC_LIBRARY_PATH.mkdir(exist_ok=True)


# ============================================================================
# STATIC FILES
# ============================================================================

@app.route('/')
def serve_index():
    """Serve the main HTML page."""
    return send_from_directory(app.static_folder, 'index.html')


@app.route('/<path:path>')
def serve_static(path):
    """Serve static files."""
    return send_from_directory(app.static_folder, path)


# ============================================================================
# RECOGNITION API
# ============================================================================

@app.route('/api/recognize', methods=['POST'])
def recognize_audio():
    """
    Recognize a song from audio data.
    
    Accepts:
    - audio file upload (multipart/form-data)
    - base64 encoded audio (JSON)
    
    Returns:
    - Matched song info or error
    """
    try:
        audio_data = None
        
        # Handle file upload
        if 'audio' in request.files:
            audio_file = request.files['audio']
            # Save to temporary file
            with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as tmp:
                audio_file.save(tmp.name)
                fingerprints = fingerprint_audio(file_path=tmp.name)
                os.unlink(tmp.name)
        
        # Handle base64 audio
        elif request.is_json and 'audio' in request.json:
            audio_b64 = request.json['audio']
            audio_data = base64.b64decode(audio_b64)
            fingerprints = fingerprint_audio_bytes(audio_data)
        
        else:
            return jsonify({
                "success": False,
                "error": "No audio data provided"
            }), 400
        
        # Match fingerprints
        matcher = get_matcher()
        result = matcher.match(fingerprints)
        
        if result:
            return jsonify({
                "success": True,
                "match": result.to_dict()
            })
        else:
            return jsonify({
                "success": True,
                "match": None,
                "message": "No match found"
            })
    
    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


# ============================================================================
# LIBRARY MANAGEMENT API
# ============================================================================

@app.route('/api/songs', methods=['GET'])
def list_songs():
    """Get all songs in the library."""
    db = get_database()
    songs = db.get_all_songs()
    
    return jsonify({
        "success": True,
        "songs": [song.to_dict() for song in songs],
        "count": len(songs)
    })


@app.route('/api/songs/<int:song_id>', methods=['GET'])
def get_song(song_id):
    """Get a specific song by ID."""
    db = get_database()
    song = db.get_song(song_id)
    
    if song:
        return jsonify({
            "success": True,
            "song": song.to_dict()
        })
    else:
        return jsonify({
            "success": False,
            "error": "Song not found"
        }), 404


@app.route('/api/songs', methods=['POST'])
def add_song():
    """
    Add a new song to the library.
    
    Expects multipart/form-data with:
    - file: MP3 file
    - title: Song title
    - artist: Artist name
    - album: Album name (optional)
    """
    try:
        if 'file' not in request.files:
            return jsonify({
                "success": False,
                "error": "No file provided"
            }), 400
        
        file = request.files['file']
        title = request.form.get('title', file.filename)
        artist = request.form.get('artist', 'Unknown Artist')
        album = request.form.get('album')
        artwork_url = request.form.get('artwork_url')
        
        # Save file
        filename = f"{len(os.listdir(MUSIC_LIBRARY_PATH)) + 1}_{artist}_{title}.mp3"
        filename = "".join(c for c in filename if c.isalnum() or c in '._- ')
        file_path = MUSIC_LIBRARY_PATH / filename
        file.save(str(file_path))
        
        # Get duration
        duration = get_audio_duration(str(file_path))
        
        # Create song record
        db = get_database()
        song = Song(
            id=None,
            title=title,
            artist=artist,
            album=album,
            duration=duration,
            file_path=str(file_path),
            artwork_url=artwork_url
        )
        song_id = db.add_song(song)
        
        # Generate and store fingerprints
        fingerprints = fingerprint_audio(file_path=str(file_path))
        db.add_fingerprints(song_id, fingerprints)
        
        return jsonify({
            "success": True,
            "song_id": song_id,
            "fingerprint_count": len(fingerprints),
            "message": f"Added '{title}' by {artist}"
        })
    
    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@app.route('/api/songs/<int:song_id>', methods=['DELETE'])
def delete_song(song_id):
    """Delete a song from the library."""
    db = get_database()
    
    # Get song to delete file
    song = db.get_song(song_id)
    if not song:
        return jsonify({
            "success": False,
            "error": "Song not found"
        }), 404
    
    # Delete from database
    db.delete_song(song_id)
    
    # Delete file if exists
    if os.path.exists(song.file_path):
        os.unlink(song.file_path)
    
    return jsonify({
        "success": True,
        "message": f"Deleted song {song_id}"
    })


# ============================================================================
# INDEXING API
# ============================================================================

@app.route('/api/index', methods=['POST'])
def index_library():
    """
    Index all MP3 files in the music library folder.
    Useful for bulk importing songs.
    """
    try:
        db = get_database()
        indexed = 0
        skipped = 0
        errors = []
        
        for file_path in MUSIC_LIBRARY_PATH.glob("*.mp3"):
            # Skip if already indexed
            if db.song_exists(str(file_path)):
                skipped += 1
                continue
            
            try:
                # Extract metadata from filename (format: id_artist_title.mp3)
                parts = file_path.stem.split('_', 2)
                if len(parts) >= 3:
                    artist = parts[1]
                    title = parts[2]
                else:
                    artist = "Unknown Artist"
                    title = file_path.stem
                
                # Get duration
                duration = get_audio_duration(str(file_path))
                
                # Create song
                song = Song(
                    id=None,
                    title=title,
                    artist=artist,
                    album=None,
                    duration=duration,
                    file_path=str(file_path),
                    artwork_url=None
                )
                song_id = db.add_song(song)
                
                # Generate fingerprints
                fingerprints = fingerprint_audio(file_path=str(file_path))
                db.add_fingerprints(song_id, fingerprints)
                
                indexed += 1
            
            except Exception as e:
                errors.append(f"{file_path.name}: {str(e)}")
        
        return jsonify({
            "success": True,
            "indexed": indexed,
            "skipped": skipped,
            "errors": errors
        })
    
    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


# ============================================================================
# STATS API
# ============================================================================

@app.route('/api/stats', methods=['GET'])
def get_stats():
    """Get database statistics."""
    db = get_database()
    stats = db.get_stats()
    
    return jsonify({
        "success": True,
        "stats": stats
    })


# ============================================================================
# MAIN
# ============================================================================

if __name__ == '__main__':
    print("🎵 Shazam Clone API Server")
    print(f"📁 Music library: {MUSIC_LIBRARY_PATH}")
    print("🌐 Starting server on http://localhost:5002")
    
    app.run(debug=True, host='0.0.0.0', port=5002)
