# Shazam Clone

A music recognition web application that identifies songs from audio samples using audio fingerprinting technology.

## 🎯 Features

- Record audio from microphone
- Identify songs in 3-10 seconds
- Display song metadata (title, artist, album art)
- Web-based interface

## 🛠️ Tech Stack

- **Backend**: Python 3.10+, Flask
- **Audio Processing**: librosa, NumPy, SciPy
- **Database**: SQLite (dev) / PostgreSQL (prod)
- **Frontend**: HTML5, CSS3, JavaScript, Web Audio API

## 📁 Project Structure

```
Shazam_Clone/
├── backend/
│   ├── app.py              # Flask application
│   ├── fingerprint.py      # Audio fingerprinting engine
│   ├── database.py         # Database operations
│   ├── matcher.py          # Matching algorithm
│   └── utils.py            # Utility functions
├── frontend/
│   ├── index.html
│   ├── css/
│   └── js/
├── music_library/          # MP3 files
├── tests/
├── requirements.txt
└── README.md
```

## 🚀 Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Run the application
python backend/app.py
```

## 📝 License

MIT License - For educational/portfolio purposes only.
