# 🎵 Clone Shazam - Documentation Technique Complète

## Table des Matières
1. [Introduction](#introduction)
2. [Vue d'Ensemble du Système](#vue-densemble-du-système)
3. [Étape 1: Acquisition Audio](#étape-1-acquisition-audio)
4. [Étape 2: Transformée de Fourier (STFT)](#étape-2-transformée-de-fourier-stft)
5. [Étape 3: Génération du Spectrogramme](#étape-3-génération-du-spectrogramme)
6. [Étape 4: Détection des Pics](#étape-4-détection-des-pics)
7. [Étape 5: Création des Empreintes (Fingerprints)](#étape-5-création-des-empreintes-fingerprints)
8. [Étape 6: Stockage en Base de Données](#étape-6-stockage-en-base-de-données)
9. [Étape 7: Algorithme de Matching](#étape-7-algorithme-de-matching)
10. [Architecture du Code](#architecture-du-code)
11. [Paramètres et Optimisation](#paramètres-et-optimisation)
12. [Glossaire](#glossaire)

---

## Introduction

### Qu'est-ce que Shazam?

Shazam est une application qui permet d'identifier une chanson en quelques secondes simplement en "écoutant" un extrait audio. Notre clone reproduit cette fonctionnalité en utilisant les mêmes principes algorithmiques.

### Le Défi

Imaginez une base de données de 10 millions de chansons. Comparer un extrait de 8 secondes directement avec chaque chanson prendrait des heures. L'algorithme Shazam résout ce problème en créant des **empreintes digitales audio** qui permettent une recherche quasi-instantanée.

### Analogie Simple

Pensez aux empreintes digitales humaines:
- Chaque personne a des empreintes uniques
- On ne compare pas l'intégralité du doigt, juste les points caractéristiques
- La comparaison est rapide car on cherche des correspondances précises

L'audio fonctionne de la même façon: on extrait des "points caractéristiques" du son.

---

## Vue d'Ensemble du Système

```
┌──────────────────────────────────────────────────────────────────────────┐
│                         PHASE D'INDEXATION                                │
│                    (Une seule fois par chanson)                           │
│                                                                           │
│   ┌─────────┐    ┌─────────┐    ┌─────────┐    ┌─────────┐    ┌────────┐ │
│   │  Fichier│───►│  STFT   │───►│Spectro- │───►│Détection│───►│ Hashes │ │
│   │   MP3   │    │(Fourier)│    │ gramme  │    │  Pics   │    │   DB   │ │
│   └─────────┘    └─────────┘    └─────────┘    └─────────┘    └────────┘ │
└──────────────────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────────────────┐
│                       PHASE DE RECONNAISSANCE                             │
│                     (À chaque recherche)                                  │
│                                                                           │
│   ┌─────────┐    ┌─────────┐    ┌─────────┐    ┌─────────┐    ┌────────┐ │
│   │  Micro  │───►│  STFT   │───►│Spectro- │───►│  Query  │───►│ Match! │ │
│   │ 8 sec   │    │(Fourier)│    │ gramme  │    │ Hashes  │    │        │ │
│   └─────────┘    └─────────┘    └─────────┘    └─────────┘    └────────┘ │
└──────────────────────────────────────────────────────────────────────────┘
```

---

## Étape 1: Acquisition Audio

### Paramètres d'Acquisition

| Paramètre | Valeur | Explication |
|-----------|--------|-------------|
| **Taux d'échantillonnage** | 11,025 Hz | Nombre d'échantillons par seconde |
| **Canaux** | Mono | Un seul canal audio |
| **Durée d'enregistrement** | 8 secondes | Durée optimale pour la reconnaissance |

### Pourquoi 11,025 Hz?

Le taux standard est 44,100 Hz (qualité CD), mais nous utilisons 11,025 Hz car:

1. **Efficacité**: 4× moins de données à traiter
2. **Suffisance**: La plupart des caractéristiques musicales sont sous 5,500 Hz
3. **Théorème de Nyquist**: Fréquence max détectable = Taux/2 = 5,512 Hz

### Code Correspondant

```python
# Dans fingerprint.py
SAMPLE_RATE = 11025  # Hz
MONO = True          # Signal mono

def load_audio(file_path):
    y, sr = librosa.load(file_path, sr=SAMPLE_RATE, mono=MONO)
    return y, sr
```

---

## Étape 2: Transformée de Fourier (STFT)

### Le Problème

Un signal audio brut est une séquence de valeurs d'amplitude dans le temps:
```
[0.1, -0.3, 0.5, -0.2, 0.4, ...]  ← Difficile à interpréter!
```

### La Solution: Transformée de Fourier

La **Transformée de Fourier** décompose un signal en ses fréquences constituantes.

**Analogie**: Imaginez un accord de piano (Do-Mi-Sol joués ensemble). La transformée de Fourier sépare cet accord en ses trois notes individuelles.

### Transformée de Fourier à Court Terme (STFT)

Une simple transformée de Fourier donne les fréquences globales, mais perd l'information temporelle. La **STFT** résout ce problème:

1. **Découpe** le signal en petites fenêtres (ex: 93ms)
2. **Applique** une transformée de Fourier à chaque fenêtre
3. **Glisse** la fenêtre dans le temps (avec chevauchement)

```
Signal Audio:
────────────────────────────────────────────────►
    ├────┤         Fenêtre 1 → FFT → Fréquences à t=0
       ├────┤      Fenêtre 2 → FFT → Fréquences à t=1
          ├────┤   Fenêtre 3 → FFT → Fréquences à t=2
             ...
```

### Paramètres STFT

| Paramètre | Valeur | Explication |
|-----------|--------|-------------|
| **N_FFT** | 2048 | Taille de la fenêtre (2048 échantillons ≈ 186ms) |
| **HOP_LENGTH** | 512 | Décalage entre fenêtres (512 échantillons ≈ 46ms) |
| **WINDOW** | Hann | Fonction de fenêtrage pour éviter les artefacts |

### La Fenêtre de Hann

Sans fenêtrage, les bords de chaque segment créent des fréquences parasites. La **fenêtre de Hann** atténue progressivement les bords:

```
            ┌───────────────┐
           ╱                 ╲
          ╱                   ╲
         ╱                     ╲
────────╱                       ╲────────
        0                       2048
```

### Code Correspondant

```python
# Dans fingerprint.py
N_FFT = 2048
HOP_LENGTH = 512
WINDOW = 'hann'

def generate_spectrogram(audio, sr):
    # Calcul de la STFT
    stft = librosa.stft(audio, n_fft=N_FFT, hop_length=HOP_LENGTH, window=WINDOW)
    
    # Conversion en décibels (échelle logarithmique)
    S_db = librosa.amplitude_to_db(np.abs(stft), ref=np.max)
    
    return S_db
```

---

## Étape 3: Génération du Spectrogramme

### Qu'est-ce qu'un Spectrogramme?

Un spectrogramme est une représentation visuelle 2D du son:

```
Fréquence (Hz)
     ▲
5512 │░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░
     │░░░░░░░░░░░▓▓▓░░░░░░░░░▓▓▓░░░░░░░░░░░░░░░░░
4000 │░░░░░░░░░▓▓▓▓▓▓▓░░░░░▓▓▓▓▓▓▓░░░░░░░░░░░░░░░
     │░░░░░░░▓▓▓▓▓▓▓▓▓▓░░▓▓▓▓▓▓▓▓▓▓░░░░░░░░░░░░░░
2000 │░░░░░▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓░░░░░░░░░░░░
     │░░░▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓░░░░░░░░░░
 500 │▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓
     │▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓
     └────────────────────────────────────────────► Temps
        0s        2s        4s        6s        8s
        
     Légende: ░ = Faible intensité, ▓ = Forte intensité
```

### Dimensions du Spectrogramme

Pour 8 secondes d'audio à 11,025 Hz avec nos paramètres:

```
Nombre de frames temporelles = (8 × 11025) / 512 ≈ 172 frames
Nombre de bins de fréquence = N_FFT / 2 + 1 = 1025 bins

→ Matrice de taille: 1025 × 172
```

### Échelle en Décibels (dB)

L'oreille humaine perçoit le son de façon logarithmique. On convertit donc les amplitudes en décibels:

```
dB = 20 × log₁₀(amplitude / référence)
```

**Valeurs typiques**:
- 0 dB = sons les plus forts
- -40 dB = sons modérés
- -80 dB = quasi-silence

---

## Étape 4: Détection des Pics

### Pourquoi Détecter des Pics?

Le spectrogramme contient trop d'information. On extrait uniquement les **maxima locaux** qui représentent les éléments les plus saillants du son (notes, percussions, etc.).

### Algorithme de Détection

Un point (t, f) est un **pic** si:

1. Son amplitude > seuil minimum (-50 dB)
2. C'est un maximum local dans un voisinage de 10×10

```
                    Voisinage 10×10
                 ┌─────────────────┐
                 │  ░  ░  ░  ░  ░  │
                 │  ░  ░  ░  ░  ░  │
                 │  ░  ░  ★  ░  ░  │  ★ = Pic (valeur max)
                 │  ░  ░  ░  ░  ░  │
                 │  ░  ░  ░  ░  ░  │
                 └─────────────────┘
```

### Paramètres de Détection

| Paramètre | Valeur | Effet |
|-----------|--------|-------|
| **PEAK_NEIGHBORHOOD_SIZE** | 10 | Taille du voisinage pour le maximum local |
| **MIN_AMPLITUDE** | -50 dB | Seuil minimum pour considérer un pic |
| **PEAKS_PER_SECOND** | 50 | Densité cible de pics |

### Code Correspondant

```python
# Dans fingerprint.py
def detect_peaks(spectrogram):
    # Structure pour la détection de maxima locaux
    struct = generate_binary_structure(2, 1)
    neighborhood = iterate_structure(struct, PEAK_NEIGHBORHOOD_SIZE)
    
    # Trouver les maxima locaux
    local_max = maximum_filter(spectrogram, footprint=neighborhood) == spectrogram
    
    # Appliquer le seuil d'amplitude
    threshold_mask = spectrogram > MIN_AMPLITUDE
    
    # Combiner les conditions
    peaks_mask = local_max & threshold_mask
    
    # Extraire les coordonnées (fréquence, temps)
    peaks = np.argwhere(peaks_mask)
    
    return peaks  # Liste de (freq_bin, time_frame)
```

### Résultat

Pour une chanson de 3 minutes, on obtient environ **3,000 à 10,000 pics**.

---

## Étape 5: Création des Empreintes (Fingerprints)

### Le Problème des Pics Seuls

Un pic isolé (ex: 1000 Hz à t=2.5s) n'est pas assez distinctif. La même fréquence peut apparaître dans des millions de chansons.

### Solution: Combinaisons de Pics

On crée des **paires de pics** proches dans le temps. Chaque paire génère un hash unique:

```
Hash = SHA256(freq1 + freq2 + delta_time)
```

### L'Approche "Target Zone"

Pour chaque pic "ancre" A, on cherche des pics "cibles" dans une zone définie:

```
Fréquence
    ▲
    │                    ┌──────────────────┐
    │                    │   Zone Cible     │
    │                    │  ★  ★     ★      │
    │         ◆ Ancre    │     ★   ★        │
    │                    │  ★     ★    ★    │
    │                    └──────────────────┘
    └────────────────────────────────────────► Temps
              │←── MIN ──│←── MAX_TIME ────→│
                  DELTA         DELTA
```

### Paramètres de Fingerprinting

| Paramètre | Valeur | Description |
|-----------|--------|-------------|
| **FAN_VALUE** | 10 | Nombre de cibles par ancre |
| **MIN_TIME_DELTA** | 0 | Délai minimum entre ancre et cible |
| **MAX_TIME_DELTA** | 100 | Délai maximum (en frames) |

### Structure d'un Fingerprint

Chaque fingerprint contient:

```
┌───────────────────────────────────────────────────────┐
│  HASH (32 bytes)          │  OFFSET (entier)          │
├───────────────────────────┼───────────────────────────┤
│  SHA256(f1 + f2 + Δt)     │  Position dans la chanson │
└───────────────────────────────────────────────────────┘
```

### Exemple Concret

```
Pic Ancre A: freq=1000 Hz, time=100
Pic Cible B: freq=2500 Hz, time=115

Données à hasher: "1000|2500|15"
Hash résultant: "a3f8c2b1e9d4..."
Offset: 100 (position de l'ancre)

→ Fingerprint: ("a3f8c2b1e9d4...", 100)
```

### Code Correspondant

```python
# Dans fingerprint.py
def generate_fingerprints(peaks):
    fingerprints = []
    
    # Trier par temps
    peaks = sorted(peaks, key=lambda p: p[1])
    
    for i, anchor in enumerate(peaks):
        anchor_freq, anchor_time = anchor
        
        # Chercher les cibles dans la zone
        for j in range(i + 1, min(i + FAN_VALUE + 1, len(peaks))):
            target = peaks[j]
            target_freq, target_time = target
            
            delta_time = target_time - anchor_time
            
            if MIN_TIME_DELTA <= delta_time <= MAX_TIME_DELTA:
                # Créer le hash
                data = f"{anchor_freq}|{target_freq}|{delta_time}"
                hash_val = hashlib.sha256(data.encode()).hexdigest()[:16]
                
                fingerprints.append((hash_val, anchor_time))
    
    return fingerprints
```

### Volume de Données

Pour une chanson de 3 minutes:
- ~5,000 pics détectés
- ~150,000 fingerprints générés
- Stockage: ~2.5 MB par chanson

---

## Étape 6: Stockage en Base de Données

### Structure SQLite

```sql
-- Table des chansons
CREATE TABLE songs (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    artist TEXT NOT NULL,
    album TEXT,
    duration REAL,
    file_path TEXT UNIQUE,
    artwork_url TEXT,
    created_at TIMESTAMP
);

-- Table des fingerprints
CREATE TABLE fingerprints (
    id INTEGER PRIMARY KEY,
    song_id INTEGER,           -- Référence vers songs
    hash TEXT NOT NULL,        -- Le hash hexadécimal
    time_offset INTEGER,       -- Position dans la chanson
    FOREIGN KEY (song_id) REFERENCES songs(id)
);

-- Index pour recherche rapide par hash
CREATE INDEX idx_fingerprint_hash ON fingerprints(hash);
```

### Pourquoi l'Index est Crucial?

Sans index, chercher un hash parmi 3 millions nécessite de parcourir chaque ligne → O(n).

Avec un index B-tree, la recherche est logarithmique → O(log n).

```
Recherche de "a3f8c2b1...":

SANS INDEX (O(n)):               AVEC INDEX (O(log n)):
┌─────────────┐                  ┌─────────────┐
│ a1... ✗     │                  │   h...      │
│ b2... ✗     │                  ├──────┴──────┤
│ c3... ✗     │                  │ d...  │ m...│
│ ...         │  ← 3M lignes     ├───┴───┼───┴─┤
│ a3f8... ✓   │                  │a3...✓ │     │
└─────────────┘                  └────────────-┘
  ~1.5M opérations                 ~22 opérations
```

---

## Étape 7: Algorithme de Matching

### Le Principe Fondamental

Quand une chanson est jouée, même un court extrait produira des hashes **identiques** à ceux stockés en base. De plus, ces hashes auront un **décalage temporel cohérent**.

### Exemple Illustré

```
Chanson complète (stockée en DB):
0s──────────────────────────────────────────180s
    │                                      │
    ├──Hash A à t=45s                      │
    ├──Hash B à t=47s                      │
    ├──Hash C à t=50s                      │
    └──Hash D à t=52s                      │

Extrait enregistré (8s à partir de 45s):
0s────────8s
    │      │
    ├──Hash A' à t=0s  (même hash que A)
    ├──Hash B' à t=2s  (même hash que B)
    ├──Hash C' à t=5s  (même hash que C)
    └──Hash D' à t=7s  (même hash que D)

Calcul du décalage:
    Hash A: 45 - 0 = 45
    Hash B: 47 - 2 = 45  ← Tous ont le
    Hash C: 50 - 5 = 45     même décalage!
    Hash D: 52 - 7 = 45
```

### Algorithme de Vote

```
1. Pour chaque hash de la query:
   - Chercher ce hash dans la DB
   - Pour chaque correspondance: calculer (db_offset - query_offset)

2. Regrouper par chanson et compter les décalages

3. La chanson avec le plus de décalages identiques gagne!
```

### Histogramme des Décalages

```
Pour "Ketsa - Earth":
Décalage (frames)  Nombre de matches
        ▼                ▼
   45   │████████████████████████████████  7705 ← MAXIMUM
   46   │██  23
   47   │█  12
   50   │███  45
   ...

→ Décalage dominant = 45 → Match confirmé!
```

### Calcul de la Confidence

```python
confidence = min(100, (matches_alignés / total_fingerprints_query) × 200)

Exemple:
    7705 matches alignés / 8655 fingerprints query × 200 = 178%
    → Plafonné à 100%
```

### Code Correspondant

```python
# Dans matcher.py
def match(self, query_fingerprints):
    # Extraire les hashes de la query
    query_hashes = [fp[0] for fp in query_fingerprints]
    
    # Chercher en DB
    db_matches = self.db.find_matches(query_hashes)
    
    # Calculer les décalages pour chaque chanson
    song_offsets = defaultdict(list)
    for song_id, hash_val, db_offset in db_matches:
        query_offset = query_hash_to_offsets[hash_val]
        offset_diff = db_offset - query_offset
        song_offsets[song_id].append(offset_diff)
    
    # Trouver le décalage le plus fréquent par chanson
    for song_id, offsets in song_offsets.items():
        offset_histogram = Counter(offsets)
        best_offset, count = offset_histogram.most_common(1)[0]
        
        if count >= MIN_MATCHES:
            # Chanson trouvée!
            return song_id, count, best_offset
```

---

## Architecture du Code

### Structure des Fichiers

```
Shazam_Clone/
├── backend/
│   ├── app.py           # Serveur API Flask
│   ├── fingerprint.py   # Génération des empreintes
│   ├── database.py      # Gestion SQLite
│   └── matcher.py       # Algorithme de matching
├── frontend/
│   ├── index.html       # Interface utilisateur
│   ├── css/style.css    # Styles
│   └── js/app.js        # Logique JavaScript
├── music_library/       # Dossier des MP3
├── shazam_clone.db      # Base de données SQLite
├── index_songs.py       # Script d'indexation
└── requirements.txt     # Dépendances Python
```

### Flux de Données

```
┌─────────────────────────────────────────────────────────────────┐
│                        FRONTEND (Browser)                        │
├─────────────────────────────────────────────────────────────────┤
│  1. Capture audio via Web Audio API (8 secondes)                │
│  2. Encode en WebM et envoie POST /api/recognize                │
│  3. Affiche le résultat (titre, artiste, confidence)            │
└─────────────────────────────────┬───────────────────────────────┘
                                  │ HTTP POST
                                  ▼
┌─────────────────────────────────────────────────────────────────┐
│                        BACKEND (Flask)                           │
├─────────────────────────────────────────────────────────────────┤
│  app.py:                                                         │
│    - Reçoit le fichier audio                                    │
│    - Appelle fingerprint.fingerprint_audio()                    │
│    - Appelle matcher.match()                                    │
│    - Retourne le résultat JSON                                  │
├─────────────────────────────────────────────────────────────────┤
│  fingerprint.py:                                                 │
│    - load_audio() → Signal numpy                                │
│    - generate_spectrogram() → Matrice 2D                        │
│    - detect_peaks() → Liste de coordonnées                      │
│    - generate_fingerprints() → Liste (hash, offset)             │
├─────────────────────────────────────────────────────────────────┤
│  matcher.py:                                                     │
│    - Cherche les hashes en DB                                   │
│    - Calcule les décalages                                      │
│    - Trouve la chanson correspondante                           │
├─────────────────────────────────────────────────────────────────┤
│  database.py:                                                    │
│    - Stocke/récupère les fingerprints                           │
│    - Requêtes SQL optimisées                                    │
└─────────────────────────────────────────────────────────────────┘
```

---

## Paramètres et Optimisation

### Tableau Récapitulatif

| Catégorie | Paramètre | Valeur | Impact |
|-----------|-----------|--------|--------|
| **Audio** | SAMPLE_RATE | 11,025 Hz | ↑ = meilleure résolution fréquentielle, plus lent |
| | Durée d'enregistrement | 8s | ↑ = plus de fingerprints, plus précis |
| **STFT** | N_FFT | 2048 | ↑ = meilleure résolution fréquentielle |
| | HOP_LENGTH | 512 | ↓ = meilleure résolution temporelle |
| **Pics** | PEAK_NEIGHBORHOOD_SIZE | 10 | ↓ = plus de pics |
| | MIN_AMPLITUDE | -50 dB | ↓ = plus de pics (plus sensible) |
| **Fingerprints** | FAN_VALUE | 10 | ↑ = plus de fingerprints par pic |
| | MAX_TIME_DELTA | 100 | ↑ = paires plus espacées |
| **Matching** | MIN_MATCHES | 3 | ↓ = plus sensible, risque faux positifs |
| | MIN_CONFIDENCE | 5% | ↓ = accepte des matches faibles |

### Trade-offs

```
       Sensibilité  ◄────────────────────────►  Précision
       
Plus de pics        │                         │  Moins de pics
Seuils bas          │      ÉQUILIBRE          │  Seuils élevés
Plus de fingerprints│      OPTIMAL            │  Moins de fingerprints
                    │         ★               │
                    
       ✓ Détecte les sons faibles             ✓ Moins de faux positifs
       ✗ Plus de faux positifs                ✗ Rate les matches subtils
       ✗ Plus lent                            ✓ Plus rapide
```

---

## Glossaire

| Terme | Définition |
|-------|------------|
| **FFT** | Fast Fourier Transform - Algorithme efficace pour calculer la transformée de Fourier |
| **STFT** | Short-Time Fourier Transform - FFT appliquée à des fenêtres glissantes |
| **Spectrogramme** | Représentation 2D du son (temps × fréquence) |
| **Pic** | Maximum local dans le spectrogramme |
| **Fingerprint** | Paire (hash, offset) identifiant un moment du son |
| **Hash** | Empreinte cryptographique (ex: SHA256) |
| **Offset** | Position temporelle dans la chanson (en frames) |
| **Frame** | Une "tranche" temporelle du spectrogramme |
| **Bin** | Une "tranche" fréquentielle du spectrogramme |
| **dB (Décibel)** | Échelle logarithmique de l'amplitude sonore |
| **N_FFT** | Taille de la fenêtre d'analyse Fourier |
| **HOP_LENGTH** | Décalage entre fenêtres successives |
| **Query** | L'extrait audio à identifier |
| **Match** | Correspondance trouvée entre query et DB |

---

## Conclusion

L'algorithme Shazam repose sur trois innovations clés:

1. **Représentation robuste**: Le spectrogramme capture l'essence du son, résistant au bruit
2. **Fingerprints combinatoires**: Les paires de pics créent des identifiants quasi-uniques
3. **Matching temporel**: L'alignement des décalages filtre les faux positifs

Cette approche permet de matcher un extrait de 8 secondes contre des millions de chansons en moins d'une seconde!

---

*Document généré le 2 janvier 2026*
*Clone Shazam - Documentation Technique v1.0*
