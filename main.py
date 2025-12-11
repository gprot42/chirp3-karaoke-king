# Filename: main.py
import os
import logging
import json
import difflib
import re
import sys
import time
import random
import traceback
import warnings
from io import BytesIO
from concurrent.futures import ThreadPoolExecutor, as_completed

# Suppress Python version deprecation warnings from Google Cloud
warnings.filterwarnings("ignore", category=FutureWarning, module="google.api_core._python_version_support")

# --- LOGGING SETUP ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# --- LIBRARY CHECKS ---
print("\n🔍 --- SYSTEM CHECK ---")
try:
    import jellyfish
    JELLYFISH_AVAILABLE = True
    print("✅ 'jellyfish' library loaded (Enhanced Fuzzy Matching enabled)")
except ImportError:
    JELLYFISH_AVAILABLE = False
    print("⚠️  'jellyfish' NOT found. Using basic matching. (pip install jellyfish)")

try:
    import google.auth
    from google.cloud.speech_v2 import SpeechClient
    from google.cloud.speech_v2.types import RecognitionConfig, RecognizeRequest, RecognitionFeatures
    from google.api_core import exceptions as gcp_exceptions
    import grpc
    GCP_AVAILABLE = True
    print("✅ Google Cloud libraries loaded")
except ImportError:
    GCP_AVAILABLE = False
    gcp_exceptions = None
    print("❌ Google Cloud libraries NOT found. (pip install google-cloud-speech)")

# Check for pydub (audio processing)
try:
    from pydub import AudioSegment
    PYDUB_AVAILABLE = True
    print("✅ 'pydub' library loaded (Audio chunking enabled)")
except ImportError:
    PYDUB_AVAILABLE = False
    print("⚠️  'pydub' NOT found. Long audio handling disabled. (pip install pydub)")

from flask import Flask, render_template, request, jsonify, send_from_directory

app = Flask(__name__)

# --- CONFIGURATION ---
LOCATION = "us" 
API_ENDPOINT = f"{LOCATION}-speech.googleapis.com"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SONGS_DIR = os.path.join(BASE_DIR, 'songs-karaoke')
SONGS_DB_PATH = os.path.join(BASE_DIR, 'songs.json')
LEADERBOARD_PATH = os.path.join(BASE_DIR, 'leaderboard.json')

# Auto-detect Project ID
PROJECT_ID = os.environ.get("GOOGLE_CLOUD_PROJECT")
if not PROJECT_ID and GCP_AVAILABLE:
    try:
        _, PROJECT_ID = google.auth.default()
    except Exception as e:
        print(f"⚠️  Auth Error: {e}")

print(f"ℹ️  Project ID: {PROJECT_ID if PROJECT_ID else 'NOT SET (Check GOOGLE_CLOUD_PROJECT)'}")
print("----------------------\n")

# Ensure templates directory exists
TEMPLATE_DIR = os.path.join(BASE_DIR, 'templates')
if not os.path.exists(TEMPLATE_DIR):
    os.makedirs(TEMPLATE_DIR)

# --- DATA HELPERS ---
def load_json(path, default=None):
    if not os.path.exists(path): return default if default is not None else {}
    try:
        with open(path, 'r', encoding='utf-8') as f: return json.load(f)
    except: return default if default is not None else {}

def save_json(path, data):
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2)

# --- AUDIO CHUNKING ---
def chunk_audio(audio_bytes, chunk_duration_seconds=10):
    """
    Split audio into chunks that are smaller than the API limit (60 seconds).
    Using 10-second chunks for better responsiveness and parallel processing.
    Returns list of audio bytes chunks.
    """
    if not PYDUB_AVAILABLE:
        print("⚠️  Cannot chunk audio - pydub not installed")
        return [audio_bytes]
    
    try:
        # Load audio from bytes
        audio = AudioSegment.from_file(BytesIO(audio_bytes))
        duration_ms = len(audio)
        duration_seconds = duration_ms / 1000
        
        print(f"📏 Audio duration: {duration_seconds:.1f} seconds")
        
        # If audio is short enough, return as-is
        if duration_seconds <= chunk_duration_seconds:
            print(f"✓ Audio within {chunk_duration_seconds}s, no chunking needed")
            return [audio_bytes]
        
        # Calculate number of chunks needed
        chunk_duration_ms = chunk_duration_seconds * 1000
        chunks = []
        
        for start_ms in range(0, duration_ms, chunk_duration_ms):
            end_ms = min(start_ms + chunk_duration_ms, duration_ms)
            chunk = audio[start_ms:end_ms]
            
            # Export chunk to bytes
            buffer = BytesIO()
            chunk.export(buffer, format="webm")
            chunks.append(buffer.getvalue())
            
            print(f"  ✂️  Chunk {len(chunks)}: {start_ms/1000:.1f}s - {end_ms/1000:.1f}s ({(end_ms-start_ms)/1000:.1f}s)")
        
        print(f"✅ Split into {len(chunks)} chunks of ~{chunk_duration_seconds}s each")
        return chunks
        
    except Exception as e:
        print(f"❌ Error chunking audio: {e}")
        traceback.print_exc()
        return [audio_bytes]

# --- PARALLEL CHUNK PROCESSING ---
def process_chunk(chunk_idx, chunk_content, client, parent, config):
    """Process a single audio chunk - designed for parallel execution"""
    try:
        request_obj = RecognizeRequest(
            recognizer=f"{parent}/recognizers/_", 
            config=config,
            content=chunk_content,
        )
        
        start_time = time.time()
        response = client.recognize(request=request_obj)
        elapsed = time.time() - start_time
        
        if not response.results:
            print(f"   ⚠️  Chunk {chunk_idx + 1}: No results (empty) [{elapsed:.1f}s]")
            return (chunk_idx, "")
        else:
            chunk_transcript = " ".join([r.alternatives[0].transcript for r in response.results if r.alternatives])
            print(f"   ✅ Chunk {chunk_idx + 1}: '{chunk_transcript[:60]}...' [{elapsed:.1f}s]")
            return (chunk_idx, chunk_transcript)
            
    except Exception as chunk_error:
        print(f"   ❌ Chunk {chunk_idx + 1} failed: {chunk_error}")
        return (chunk_idx, "")

# --- SCORING ENGINE ---
def normalize_text(text):
    t = text.lower()
    t = re.sub(r'[^\w\s]', '', t)
    replacements = {
        "gonna": "going to", "wanna": "want to", "cause": "because",
        "cos": "because", "em": "them", "im": "i am", "youre": "you are",
        "cant": "cannot", "dont": "do not", "wont": "will not"
    }
    return [replacements.get(w, w) for w in t.split()]

def calculate_score_advanced(user_text, official_text):
    print("\n📊 --- SCORING CALCULATION ---")
    user_words = normalize_text(user_text)
    target_words = normalize_text(official_text)
    
    print(f"🗣️  User Words ({len(user_words)}): {user_words[:20]}...")
    print(f"📄 Target Words ({len(target_words)}): {target_words[:10]}...")

    if not target_words: return 0, user_text
    
    matcher = difflib.SequenceMatcher(None, user_words, target_words)
    html_output = []
    weighted_score = 0.0
    total_possible = len(target_words)
    
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == 'equal':
            for w in user_words[i1:i2]:
                html_output.append(f"<span class='text-green-400 font-bold'>{w}</span>")
                weighted_score += 1.0
        elif tag == 'replace':
            user_segment = user_words[i1:i2]
            target_segment = target_words[j1:j2]
            for idx in range(max(len(user_segment), len(target_segment))):
                u_word = user_segment[idx] if idx < len(user_segment) else ""
                t_word = target_segment[idx] if idx < len(target_segment) else ""
                
                match_found = False
                if u_word and t_word and JELLYFISH_AVAILABLE:
                    sim = jellyfish.jaro_winkler_similarity(u_word, t_word)
                    if sim > 0.85:
                        html_output.append(f"<span class='text-green-400 font-bold'>{u_word}</span>")
                        weighted_score += 1.0
                        match_found = True
                    elif sim > 0.70:
                        html_output.append(f"<span class='text-yellow-400 font-bold'>{u_word}</span>")
                        weighted_score += 0.8
                        match_found = True
                
                if not match_found and u_word:
                    html_output.append(f"<span class='text-red-500 line-through opacity-50'>{u_word}</span>")
        elif tag == 'insert':
             pass 
        elif tag == 'delete':
            for w in user_words[i1:i2]:
                html_output.append(f"<span class='text-red-500 text-xs opacity-50'>{w}</span>")

    final_score = int((weighted_score / total_possible) * 100) if total_possible > 0 else 0
    print(f"📈 Final Score: {final_score}%")
    return min(100, final_score), " ".join(html_output)

# --- ROUTES ---
@app.route('/songs/<path:filename>')
def serve_audio(filename):
    return send_from_directory(SONGS_DIR, filename)

@app.route('/')
def index():
    songs_db = load_json(SONGS_DB_PATH)
    songs_list = []
    for key, data in songs_db.items():
        songs_list.append({
            "id": key,
            "title": data.get('title', 'Unknown'),
            "filename": data.get('filename', ''),
            "lyrics_map": data.get('lyrics_map', []),
            "start_offset": data.get('start_offset', 0)
        })
    return render_template('index.html', songs=songs_list)

@app.route('/leaderboard', methods=['GET', 'POST'])
def leaderboard():
    data = load_json(LEADERBOARD_PATH, default=[])
    if request.method == 'POST':
        entry = request.json
        if not entry or 'name' not in entry: return jsonify({'error': 'Invalid'}), 400
        data.append(entry)
        data.sort(key=lambda x: x['score'], reverse=True)
        data = data[:50]
        save_json(LEADERBOARD_PATH, data)
        return jsonify({'status': 'saved'})
    return jsonify(data)

@app.route('/transcribe', methods=['POST'])
def transcribe():
    print("\n🎤 --- STARTING TRANSCRIPTION ---")
    
    if not GCP_AVAILABLE:
        print("❌ FAILURE: Google Cloud Libraries missing.")
        return jsonify({
            'error': 'Google Cloud libraries not installed. Run: pip install google-cloud-speech',
            'transcript': '',
            'score': 0
        }), 500

    if not PROJECT_ID:
        print("❌ FAILURE: No Project ID found.")
        return jsonify({
            'error': 'No Google Cloud Project ID configured. Set GOOGLE_CLOUD_PROJECT environment variable.',
            'transcript': '',
            'score': 0
        }), 500

    audio_file = request.files.get('audio_data')
    song_id = request.form.get('song_id')
    
    if not audio_file: 
        print("❌ FAILURE: No audio file received.")
        return jsonify({'error': 'No audio file received'}), 400
    
    content = audio_file.read()
    print(f"📦 Received Audio Size: {len(content)} bytes")
    print(f"🎵 Song ID: {song_id}")

    try:
        print(f"📡 Connecting to Speech-to-Text (Project: {PROJECT_ID})...")
        client = SpeechClient(client_options={"api_endpoint": API_ENDPOINT})
        
        parent = f"projects/{PROJECT_ID}/locations/{LOCATION}"
        config = RecognitionConfig(
            auto_decoding_config={},
            language_codes=["en-US"],
            model="chirp_3", 
            features=RecognitionFeatures(enable_automatic_punctuation=True),
        )
        
        # --- CHUNK AUDIO INTO 10-SECOND SEGMENTS ---
        audio_chunks = chunk_audio(content, chunk_duration_seconds=10)
        
        # --- PROCESS ALL CHUNKS IN PARALLEL ---
        print(f"\n⚡ Processing {len(audio_chunks)} chunks in PARALLEL...")
        parallel_start = time.time()
        
        results = []
        with ThreadPoolExecutor(max_workers=min(len(audio_chunks), 10)) as executor:
            # Submit all chunks for processing simultaneously
            future_to_chunk = {
                executor.submit(process_chunk, idx, chunk, client, parent, config): idx 
                for idx, chunk in enumerate(audio_chunks)
            }
            
            # Collect results as they complete
            for future in as_completed(future_to_chunk):
                try:
                    chunk_idx, transcript = future.result()
                    results.append((chunk_idx, transcript))
                except Exception as exc:
                    chunk_idx = future_to_chunk[future]
                    print(f'   ❌ Chunk {chunk_idx + 1} generated exception: {exc}')
                    results.append((chunk_idx, ""))
        
        parallel_elapsed = time.time() - parallel_start
        
        # Sort results by chunk index to maintain temporal order
        results.sort(key=lambda x: x[0])
        all_transcripts = [transcript for _, transcript in results if transcript]
        
        # Combine all transcripts
        full_transcript = " ".join(all_transcripts)
        print(f"\n⚡ PARALLEL PROCESSING COMPLETE in {parallel_elapsed:.1f}s")
        print(f"📝 COMBINED TRANSCRIPT ({len(all_transcripts)} chunks): '{full_transcript[:150]}...'")
        
        score = 0
        comparison = ""
        
        # --- LYRICS LOOKUP ---
        songs_db = load_json(SONGS_DB_PATH)
        if song_id and song_id in songs_db:
            target_lyrics = songs_db[song_id].get('lyrics', '')
            if not target_lyrics:
                print("⚠️  WARNING: No lyrics found in database for this song!")
            else:
                score, comparison = calculate_score_advanced(full_transcript, target_lyrics)
        else:
            print(f"❌ ERROR: Song ID {song_id} not found in database.")

        return jsonify({
            'transcript': full_transcript,
            'score': score,
            'comparison': comparison
        })
    
    except gcp_exceptions.PermissionDenied as e:
        error_msg = str(e)
        print(f"❌ PERMISSION DENIED: {error_msg}")
        
        # Check if it's an API not enabled error
        if "has not been used" in error_msg or "is disabled" in error_msg or "SERVICE_DISABLED" in error_msg:
            api_url = f"https://console.developers.google.com/apis/api/speech.googleapis.com/overview?project={PROJECT_ID}"
            friendly_error = f"Speech-to-Text API is not enabled for project '{PROJECT_ID}'"
            print(f"⚠️  {friendly_error}")
            print(f"🔗 Enable it here: {api_url}")
            
            return jsonify({
                'error': 'API Not Enabled',
                'message': friendly_error,
                'instructions': 'Please enable the Cloud Speech-to-Text API for your project.',
                'enable_url': api_url,
                'transcript': '',
                'score': 0
            }), 403
        
        # Generic permission error
        return jsonify({
            'error': 'Permission Denied',
            'message': 'Check your Google Cloud credentials and permissions',
            'details': error_msg,
            'transcript': '',
            'score': 0
        }), 403
    
    except grpc.RpcError as e:
        error_msg = str(e)
        print(f"❌ GRPC ERROR: {error_msg}")
        
        # Check for API not enabled error in grpc
        if e.code() == grpc.StatusCode.PERMISSION_DENIED:
            if "has not been used" in error_msg or "is disabled" in error_msg:
                api_url = f"https://console.developers.google.com/apis/api/speech.googleapis.com/overview?project={PROJECT_ID}"
                friendly_error = f"Speech-to-Text API is not enabled for project '{PROJECT_ID}'"
                print(f"⚠️  {friendly_error}")
                print(f"🔗 Enable it here: {api_url}")
                
                return jsonify({
                    'error': 'API Not Enabled',
                    'message': friendly_error,
                    'instructions': 'Please enable the Cloud Speech-to-Text API for your project.',
                    'enable_url': api_url,
                    'transcript': '',
                    'score': 0
                }), 403
        
        # Generic gRPC error
        return jsonify({
            'error': 'gRPC Error',
            'message': 'Communication error with Google Cloud',
            'details': error_msg,
            'transcript': '',
            'score': 0
        }), 500
    
    except Exception as e:
        print("❌ FATAL ERROR during transcription:")
        traceback.print_exc()
        return jsonify({
            'error': 'Transcription Failed',
            'message': str(e),
            'transcript': '',
            'score': 0
        }), 500

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 8080))
    print(f"🚀 Server running on http://localhost:{port}")
    app.run(debug=True, host='0.0.0.0', port=port)
