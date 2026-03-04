#!/usr/bin/env python3
"""
Script pour indexer tous les MP3 dans le dossier music_library.
Génère les fingerprints et les stocke dans la base SQLite.

Usage:
    python3 index_songs.py
"""

import os
import sys
from pathlib import Path

# Ajouter le dossier backend au path
sys.path.insert(0, str(Path(__file__).parent / "backend"))

from fingerprint import fingerprint_audio, get_audio_duration
from database import get_database, Song


def index_all_songs():
    """Indexe tous les MP3 du dossier music_library."""
    
    music_dir = Path(__file__).parent / "music_library"
    db = get_database()
    
    # Trouver tous les MP3 (minuscules et majuscules)
    mp3_files = list(music_dir.glob("*.[mM][pP]3"))
    
    if not mp3_files:
        print("❌ Aucun fichier MP3 trouvé dans music_library/")
        print("   Ajoute des fichiers MP3 et relance le script.")
        return
    
    print(f"🎵 Trouvé {len(mp3_files)} fichiers MP3")
    print("-" * 50)
    
    indexed = 0
    skipped = 0
    
    for mp3_path in mp3_files:
        file_path_str = str(mp3_path)
        
        # Vérifier si déjà indexé AVEC fingerprints
        song_id = get_song_id_by_path(db, file_path_str)
        
        if song_id:
            # Chanson existe - vérifier si elle a des fingerprints
            fp_count = db.get_fingerprint_count(song_id)
            if fp_count > 0:
                print(f"⏭️  Déjà indexé ({fp_count} empreintes): {mp3_path.name}")
                skipped += 1
                continue
            else:
                print(f"🔄 Régénération empreintes pour: {mp3_path.name}...")
        else:
            print(f"🔄 Nouveau fichier: {mp3_path.name}...")
        
        try:
            # Extraire metadata du nom de fichier
            stem = mp3_path.stem
            if " - " in stem:
                artist, title = stem.split(" - ", 1)
            else:
                artist = "Unknown Artist"
                title = stem
            
            # Si la chanson n'existe pas, la créer
            if not song_id:
                # Obtenir la durée
                duration = get_audio_duration(str(mp3_path))
                
                song = Song(
                    id=None,
                    title=title.strip(),
                    artist=artist.strip(),
                    album=None,
                    duration=duration,
                    file_path=file_path_str,
                    artwork_url=None
                )
                song_id = db.add_song(song)
            
            # Générer les fingerprints
            print(f"   📊 Génération des empreintes...")
            fingerprints = fingerprint_audio(file_path=file_path_str)
            
            # Stocker les fingerprints
            db.add_fingerprints(song_id, fingerprints)
            
            print(f"   ✅ {len(fingerprints)} empreintes générées")
            indexed += 1
            
        except Exception as e:
            print(f"   ❌ Erreur: {e}")
    
    print("-" * 50)
    print(f"📊 Résumé:")
    print(f"   ✅ Indexés: {indexed}")
    print(f"   ⏭️  Ignorés: {skipped}")
    
    # Afficher stats
    stats = db.get_stats()
    print(f"\n📈 Base de données:")
    print(f"   🎵 Chansons: {stats['songs']}")
    print(f"   🔑 Fingerprints: {stats['fingerprints']}")
    print(f"   🎯 Hashes uniques: {stats['unique_hashes']}")


def get_song_id_by_path(db, file_path: str):
    """Récupère l'ID d'une chanson par son chemin de fichier."""
    import sqlite3
    conn = sqlite3.connect(db.db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM songs WHERE file_path = ?", (file_path,))
    row = cursor.fetchone()
    conn.close()
    return row[0] if row else None


if __name__ == "__main__":
    print("=" * 50)
    print("🎵 Shazam Clone - Indexation des chansons")
    print("=" * 50)
    index_all_songs()
