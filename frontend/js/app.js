/**
 * Shazam Clone - Main Application JavaScript
 * ==========================================
 * 
 * Handles:
 * - Audio recording via Web Audio API
 * - Audio visualization
 * - API communication
 * - UI state management
 */

// ============================================================================
// CONFIGURATION
// ============================================================================

const API_BASE = '/api';
const RECORDING_DURATION = 8; // seconds - longer for better accuracy

// ============================================================================
// STATE
// ============================================================================

let isRecording = false;
let mediaRecorder = null;
let audioContext = null;
let analyser = null;
let audioChunks = [];
let recordingTimer = null;
let timerValue = 0;

// ============================================================================
// DOM ELEMENTS
// ============================================================================

const elements = {
    // Views
    recognizeView: document.getElementById('recognize-view'),
    libraryView: document.getElementById('library-view'),
    statsView: document.getElementById('stats-view'),

    // Navigation
    navBtns: document.querySelectorAll('.nav-btn'),

    // Recognition
    recognizeBtn: document.getElementById('recognize-btn'),
    visualizer: document.getElementById('visualizer'),
    visualizerCanvas: document.getElementById('visualizer-canvas'),
    statusText: document.getElementById('status-text'),
    timer: document.getElementById('timer'),
    timerValue: document.getElementById('timer-value'),
    resultCard: document.getElementById('result-card'),
    resultTitle: document.getElementById('result-title'),
    resultArtist: document.getElementById('result-artist'),
    resultAlbum: document.getElementById('result-album'),
    resultArtwork: document.getElementById('result-artwork-img'),
    confidenceFill: document.getElementById('confidence-fill'),
    confidenceText: document.getElementById('confidence-text'),
    resultClose: document.getElementById('result-close'),
    noMatch: document.getElementById('no-match'),
    tryAgainBtn: document.getElementById('try-again-btn'),

    // Library
    songList: document.getElementById('song-list'),
    addSongBtn: document.getElementById('add-song-btn'),
    indexLibraryBtn: document.getElementById('index-library-btn'),
    uploadModal: document.getElementById('upload-modal'),
    uploadForm: document.getElementById('upload-form'),
    cancelUpload: document.getElementById('cancel-upload'),

    // Stats
    statSongs: document.getElementById('stat-songs'),
    statFingerprints: document.getElementById('stat-fingerprints'),
    statUnique: document.getElementById('stat-unique'),
    statAvg: document.getElementById('stat-avg'),

    // Toast
    toast: document.getElementById('toast'),
    toastMessage: document.getElementById('toast-message')
};

// ============================================================================
// NAVIGATION
// ============================================================================

function switchView(viewName) {
    // Update nav buttons
    elements.navBtns.forEach(btn => {
        btn.classList.toggle('active', btn.dataset.view === viewName);
    });

    // Update views
    document.querySelectorAll('.view').forEach(view => {
        view.classList.remove('active');
    });
    document.getElementById(`${viewName}-view`).classList.add('active');

    // Load data for specific views
    if (viewName === 'library') {
        loadSongs();
    } else if (viewName === 'stats') {
        loadStats();
    }
}

// ============================================================================
// AUDIO RECORDING
// ============================================================================

async function startRecording() {
    try {
        // Request microphone access
        const stream = await navigator.mediaDevices.getUserMedia({
            audio: {
                echoCancellation: true,
                noiseSuppression: true,
                sampleRate: 44100
            }
        });

        // Setup audio context for visualization
        audioContext = new (window.AudioContext || window.webkitAudioContext)();
        analyser = audioContext.createAnalyser();
        const source = audioContext.createMediaStreamSource(stream);
        source.connect(analyser);
        analyser.fftSize = 256;

        // Setup media recorder
        mediaRecorder = new MediaRecorder(stream, {
            mimeType: 'audio/webm'
        });

        audioChunks = [];

        mediaRecorder.ondataavailable = (event) => {
            if (event.data.size > 0) {
                audioChunks.push(event.data);
            }
        };

        mediaRecorder.onstop = async () => {
            stream.getTracks().forEach(track => track.stop());
            await processRecording();
        };

        // Start recording
        mediaRecorder.start();
        isRecording = true;

        // Update UI
        elements.recognizeBtn.classList.add('listening');
        elements.visualizer.classList.remove('hidden');
        elements.timer.classList.remove('hidden');
        elements.statusText.textContent = 'Listening...';
        elements.resultCard.classList.remove('visible');
        elements.noMatch.classList.add('hidden');

        // Start visualization
        drawVisualizer();

        // Start timer
        timerValue = 0;
        updateTimer();
        recordingTimer = setInterval(() => {
            timerValue++;
            updateTimer();

            if (timerValue >= RECORDING_DURATION) {
                stopRecording();
            }
        }, 1000);

    } catch (error) {
        console.error('Error starting recording:', error);
        showToast('Microphone access denied', 'error');
    }
}

function stopRecording() {
    if (!isRecording) return;

    isRecording = false;
    clearInterval(recordingTimer);

    if (mediaRecorder && mediaRecorder.state !== 'inactive') {
        mediaRecorder.stop();
    }

    // Update UI
    elements.recognizeBtn.classList.remove('listening');
    elements.statusText.textContent = 'Processing...';
}

async function processRecording() {
    try {
        // Create blob from recorded chunks
        const audioBlob = new Blob(audioChunks, { type: 'audio/webm' });

        // Send to API
        const formData = new FormData();
        formData.append('audio', audioBlob, 'recording.webm');

        const response = await fetch(`${API_BASE}/recognize`, {
            method: 'POST',
            body: formData
        });

        const data = await response.json();
        console.log('Recognition response:', data);

        // Reset UI
        elements.visualizer.classList.add('hidden');
        elements.timer.classList.add('hidden');

        if (data.success && data.match) {
            console.log('Match found:', data.match);
            showResult(data.match);
        } else {
            console.log('No match found');
            showNoMatch();
        }

    } catch (error) {
        console.error('Error processing recording:', error);
        elements.statusText.textContent = 'Error processing audio';
        showToast('Error recognizing song', 'error');
    }
}

function updateTimer() {
    elements.timerValue.textContent = timerValue;
}

// ============================================================================
// AUDIO VISUALIZATION
// ============================================================================

function drawVisualizer() {
    if (!isRecording || !analyser) return;

    const canvas = elements.visualizerCanvas;
    const ctx = canvas.getContext('2d');
    const bufferLength = analyser.frequencyBinCount;
    const dataArray = new Uint8Array(bufferLength);

    // Set canvas size
    canvas.width = canvas.offsetWidth * 2;
    canvas.height = canvas.offsetHeight * 2;
    ctx.scale(2, 2);

    const width = canvas.offsetWidth;
    const height = canvas.offsetHeight;

    analyser.getByteFrequencyData(dataArray);

    // Clear canvas
    ctx.clearRect(0, 0, width, height);

    // Draw bars
    const barCount = 32;
    const barWidth = width / barCount - 2;
    const barSpacing = 2;

    for (let i = 0; i < barCount; i++) {
        const dataIndex = Math.floor(i * bufferLength / barCount);
        const value = dataArray[dataIndex];
        const barHeight = (value / 255) * height * 0.8;

        const x = i * (barWidth + barSpacing);
        const y = (height - barHeight) / 2;

        // Gradient color based on height
        const gradient = ctx.createLinearGradient(0, y, 0, y + barHeight);
        gradient.addColorStop(0, '#00d4ff');
        gradient.addColorStop(1, '#0088ff');

        ctx.fillStyle = gradient;
        ctx.beginPath();
        ctx.roundRect(x, y, barWidth, barHeight, 4);
        ctx.fill();
    }

    requestAnimationFrame(drawVisualizer);
}

// ============================================================================
// RESULT DISPLAY
// ============================================================================

function showResult(match) {
    elements.resultTitle.textContent = match.song.title;
    elements.resultArtist.textContent = match.song.artist;
    elements.resultAlbum.textContent = match.song.album || '';

    if (match.song.artwork_url) {
        elements.resultArtwork.src = match.song.artwork_url;
        elements.resultArtwork.style.display = 'block';
    } else {
        elements.resultArtwork.src = '';
        elements.resultArtwork.style.display = 'none';
    }

    elements.confidenceFill.style.width = `${match.confidence}%`;
    elements.confidenceText.textContent = `Match: ${match.confidence}%`;

    elements.statusText.textContent = 'Song found!';
    elements.resultCard.classList.remove('hidden');
    elements.resultCard.classList.add('visible');
    elements.noMatch.classList.add('hidden');
}

function showNoMatch() {
    elements.statusText.textContent = 'No match found';
    elements.noMatch.classList.remove('hidden');
    elements.resultCard.classList.remove('visible');
}

function hideResult() {
    elements.resultCard.classList.remove('visible');
    elements.statusText.textContent = 'Tap to start listening';
}

// ============================================================================
// LIBRARY MANAGEMENT
// ============================================================================

async function loadSongs() {
    try {
        const response = await fetch(`${API_BASE}/songs`);
        const data = await response.json();

        if (data.success) {
            renderSongList(data.songs);
        }
    } catch (error) {
        console.error('Error loading songs:', error);
        showToast('Error loading library', 'error');
    }
}

function renderSongList(songs) {
    if (songs.length === 0) {
        elements.songList.innerHTML = '<p class="empty-state">No songs in library. Add some music!</p>';
        return;
    }

    elements.songList.innerHTML = songs.map(song => `
        <div class="song-item" data-id="${song.id}">
            <div class="song-artwork">🎵</div>
            <div class="song-info">
                <h3>${escapeHtml(song.title)}</h3>
                <p>${escapeHtml(song.artist)}</p>
            </div>
            <span class="song-duration">${formatDuration(song.duration)}</span>
            <button class="song-delete" onclick="deleteSong(${song.id})" title="Delete">🗑️</button>
        </div>
    `).join('');
}

async function addSong(formData) {
    try {
        elements.uploadModal.classList.add('hidden');
        showToast('Adding song...', 'info');

        const response = await fetch(`${API_BASE}/songs`, {
            method: 'POST',
            body: formData
        });

        const data = await response.json();

        if (data.success) {
            showToast(`Added: ${data.message}`, 'success');
            loadSongs();
        } else {
            showToast(data.error || 'Error adding song', 'error');
        }
    } catch (error) {
        console.error('Error adding song:', error);
        showToast('Error adding song', 'error');
    }
}

async function deleteSong(songId) {
    if (!confirm('Delete this song?')) return;

    try {
        const response = await fetch(`${API_BASE}/songs/${songId}`, {
            method: 'DELETE'
        });

        const data = await response.json();

        if (data.success) {
            showToast('Song deleted', 'success');
            loadSongs();
        } else {
            showToast(data.error || 'Error deleting song', 'error');
        }
    } catch (error) {
        console.error('Error deleting song:', error);
        showToast('Error deleting song', 'error');
    }
}

async function indexLibrary() {
    try {
        showToast('Indexing library...', 'info');

        const response = await fetch(`${API_BASE}/index`, {
            method: 'POST'
        });

        const data = await response.json();

        if (data.success) {
            showToast(`Indexed ${data.indexed} songs, skipped ${data.skipped}`, 'success');
            loadSongs();
        } else {
            showToast(data.error || 'Error indexing library', 'error');
        }
    } catch (error) {
        console.error('Error indexing library:', error);
        showToast('Error indexing library', 'error');
    }
}

// ============================================================================
// STATS
// ============================================================================

async function loadStats() {
    try {
        const response = await fetch(`${API_BASE}/stats`);
        const data = await response.json();

        if (data.success) {
            elements.statSongs.textContent = formatNumber(data.stats.songs);
            elements.statFingerprints.textContent = formatNumber(data.stats.fingerprints);
            elements.statUnique.textContent = formatNumber(data.stats.unique_hashes);
            elements.statAvg.textContent = formatNumber(Math.round(data.stats.avg_fingerprints_per_song));
        }
    } catch (error) {
        console.error('Error loading stats:', error);
    }
}

// ============================================================================
// UTILITIES
// ============================================================================

function showToast(message, type = 'info') {
    elements.toastMessage.textContent = message;
    elements.toast.classList.remove('hidden');
    elements.toast.classList.add('visible');

    setTimeout(() => {
        elements.toast.classList.remove('visible');
        setTimeout(() => elements.toast.classList.add('hidden'), 300);
    }, 3000);
}

function formatDuration(seconds) {
    const mins = Math.floor(seconds / 60);
    const secs = Math.floor(seconds % 60);
    return `${mins}:${secs.toString().padStart(2, '0')}`;
}

function formatNumber(num) {
    if (num >= 1000000) {
        return (num / 1000000).toFixed(1) + 'M';
    } else if (num >= 1000) {
        return (num / 1000).toFixed(1) + 'K';
    }
    return num.toString();
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

// ============================================================================
// EVENT LISTENERS
// ============================================================================

// Navigation
elements.navBtns.forEach(btn => {
    btn.addEventListener('click', () => switchView(btn.dataset.view));
});

// Recognition
elements.recognizeBtn.addEventListener('click', () => {
    if (isRecording) {
        stopRecording();
    } else {
        startRecording();
    }
});

elements.resultClose.addEventListener('click', hideResult);
elements.tryAgainBtn.addEventListener('click', () => {
    elements.noMatch.classList.add('hidden');
    elements.statusText.textContent = 'Tap to start listening';
});

// Library
elements.addSongBtn.addEventListener('click', () => {
    elements.uploadModal.classList.remove('hidden');
});

elements.cancelUpload.addEventListener('click', () => {
    elements.uploadModal.classList.add('hidden');
    elements.uploadForm.reset();
});

elements.uploadForm.addEventListener('submit', (e) => {
    e.preventDefault();

    const formData = new FormData();
    formData.append('file', document.getElementById('song-file').files[0]);
    formData.append('title', document.getElementById('song-title').value);
    formData.append('artist', document.getElementById('song-artist').value);
    formData.append('album', document.getElementById('song-album').value);

    addSong(formData);
    elements.uploadForm.reset();
});

elements.indexLibraryBtn.addEventListener('click', indexLibrary);

// Close modal on background click
elements.uploadModal.addEventListener('click', (e) => {
    if (e.target === elements.uploadModal) {
        elements.uploadModal.classList.add('hidden');
    }
});

// ============================================================================
// INITIALIZATION
// ============================================================================

document.addEventListener('DOMContentLoaded', () => {
    // Check for microphone support
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        elements.statusText.textContent = 'Microphone not supported in this browser';
        elements.recognizeBtn.disabled = true;
    }

    console.log('🎵 Shazam Clone initialized');
});
