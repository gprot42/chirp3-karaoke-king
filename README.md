# Karaoke King 🎵

> **Note:** [Gemini 3.5 Transcribe](https://ai.google.dev/gemini-api/docs/models/gemini-3.5-transcribe) supersedes Chirp 3.

Karaoke King - An advanced karaoke application with real-time transcription and scoring using Google Cloud's Chirp 3 speech recognition. Features professional-grade word-by-word lyric synchronization, fuzzy matching for accurate scoring, and a competitive leaderboard system. Built with Python Flask and modern web technologies.

## Features

- **Real-time Transcription**: Powered by Google Cloud Speech API with Chirp 3 model for accurate voice recognition
- **Karaoke Teleprompter**: Word-by-word lyric highlighting synchronized with the music
- **Advanced Scoring Engine**: Fuzzy matching with Jaro-Winkler similarity algorithm for intelligent scoring
- **Flexible Recording Options**: Choose from 10s to 60s durations or full song mode
- **Draggable Progress Bar** (NEW): Click and drag to seek anywhere in the song with smooth performance
- **Sync Adjustment**: Fine-tune lyric timing with ±0.1s adjustments
- **Leaderboard System**: Compete with other singers and track high scores
- **Audio Visualization**: Real-time frequency spectrum display during playback
- **Skip Intro Feature**: Optional jump to vocals (-5s before first lyric)
- **Visual Countdown**: 3-2-1 countdown before recording starts
- **Responsive Design**: Works seamlessly on desktops and mobile devices
- **Database Management** (NEW): Clean and rebuild or selectively remove albums
- **Special Character Support** (NEW): Import music from folders with brackets, unicode, etc.

<img width="1508" height="763" alt="Screenshot 2025-12-11 at 20 55 53" src="https://github.com/user-attachments/assets/6188911e-395b-4a78-8d64-16c86785df39" />

## Technologies Used

- **Backend**: Python Flask
- **Speech Recognition**: Google Cloud Speech-to-Text V2 (Chirp 3 model)
- **Frontend**: HTML5, Tailwind CSS, JavaScript
- **Audio Processing**: Web Audio API with real-time visualization
- **Fuzzy Matching**: Jellyfish library for Jaro-Winkler similarity scoring
- **Data Storage**: JSON files for songs and leaderboard data
- **Deployment**: Docker support included

## Installation

### Prerequisites

- Python 3.8 or higher
- uv package manager ([install here](https://docs.astral.sh/uv/getting-started/installation/))
- Google Cloud account with Speech-to-Text API enabled
- Google Cloud credentials configured

### Setup with uv

1. Clone the repository:
```bash
git clone https://github.com/gprot42/chirp3-karaoke-king.git
cd chirp3-karaoke-king
```

2. Set up Google Cloud credentials:
```bash
# Set your Google Cloud project ID
export GOOGLE_CLOUD_PROJECT="your-project-id"

# Authenticate with Google Cloud
gcloud auth application-default login

# Enable the Speech-to-Text API
gcloud services enable speech.googleapis.com
```

3. Install dependencies using uv:
```bash
uv sync
```

4. Initialize the song database:
```bash
# Download songs from Bandcamp
./03-setup_music.py --bandcamp <bandcamp_album_url> --artist "Artist Name"

# Or import from local files (supports special characters in folder names)
./03-setup_music.py --files "path/to/music/" --artist "Artist Name"

# Or see README_MUSIC_SETUP.md for detailed music setup instructions
```

5. Run the application:
```bash
uv run python main.py
```

The application will be available at `http://localhost:8080`

### Legacy pip Installation (Optional)

If you prefer to use pip instead of uv:

```bash
pip install -r requirements.txt
```

## Docker Deployment

Build and run with Docker:

```bash
docker build -t karaoke-king .
docker run -p 8080:8080 karaoke-king
```

## New Features in This Release

### User Interface Improvements
- **Draggable Progress Bar**: Smooth seeking by clicking and dragging the progress bar
  - Works on desktop (mouse) and mobile (touch)
  - Live time display during drag
  - Precise navigation to any point in the song
- **Skip Intro Default Changed**: Now disabled by default (can be enabled per recording)
- **Improved Error Messages**: Clear guidance when Google Cloud API needs enabling with direct links

### Music Management
- **Special Character Support**: Import from folders with brackets `[192kHz]`, unicode `·`, and other special characters
- **Database Cleanup Tools**:
  - `--clean` flag: Wipe and rebuild songs.json from scratch
  - `--remove-album "Name"`: Remove all songs from a specific album
  - Case-insensitive album matching
  - Shows what was removed with clear feedback

### Technical Improvements
- **Warning Suppression**: Python version deprecation warnings no longer clutter console output
- **Better Exception Handling**: Catches both gRPC and Google Cloud API exceptions properly
- **Glob Pattern Fixes**: Correctly handles directory names with special characters

## Recording Durations

Choose your preferred recording duration:
- **Quick Test**: 10 seconds
- **Short**: 20 seconds
- **Medium**: 30 seconds
- **Long**: 40 seconds
- **Extended**: 50 seconds
- **Minute**: 60 seconds
- **Full Song**: Complete track (default)

## Scoring System

The application uses an advanced AI-powered scoring engine that:
- Normalizes text and handles contractions ("gonna" → "going to")
- Uses Jaro-Winkler similarity for fuzzy matching
- Awards full points for exact matches (green)
- Gives partial credit for close matches (yellow, 80%)
- Deducts points for wrong words (red)
- Identifies missing lyrics (gray)

## Music Setup & Database Management

### Quick Import
```bash
# Import from directory (supports special characters)
./03-setup_music.py --files "Album [Special Edition]/" --artist "Artist"

# Import with album name
./03-setup_music.py --files "path/to/music/" --artist "Artist" --album "Album Name"
```

### Database Management (NEW)
```bash
# Clean and rebuild entire database
./03-setup_music.py --clean --files "path/to/all/music/" --artist "Various"

# Remove specific album (case-insensitive)
./03-setup_music.py --remove-album "Old Album Name"

# Then re-import with corrected metadata
./03-setup_music.py --files "path/to/album/" --artist "Artist" --album "New Album Name"
```

See [README_MUSIC_SETUP.md](README_MUSIC_SETUP.md) for complete documentation.

## AI Audio Separation Performance

### Why Rewriting in Rust or Go Won't Make It Faster

For this specific task (AI-based audio separation), rewriting the code in Rust or Go will not make it faster. The speed of vocal removal is determined by Deep Learning Inference (matrix multiplication), not the programming language of the script.

#### Performance Breakdown (3-minute MP3)

The time depends entirely on your Hardware (CPU vs. GPU). The programming language (Python vs. Rust/Go) contributes less than 1% to the total runtime.

| Hardware Environment | Python (Current) | Rust / Go (Hypothetical) |
|---------------------|------------------|--------------------------|
| NVIDIA GPU (RTX 3060 / 4090) | 10 - 20 Seconds | 10 - 20 Seconds |
| Apple Silicon (M1 / M2 / M3) | 30 - 60 Seconds | 30 - 60 Seconds |
| Modern CPU (Intel i7 / Ryzen 7) | 3 - 6 Minutes | 3 - 6 Minutes |
| Older CPU (Laptop) | 8 - 15 Minutes | 8 - 15 Minutes |

#### Why isn't Rust faster?

In this context, Python acts as a "remote control." When you run your script, Python organizes the file paths and then passes the heavy work to the audio-separator library. This library hands the data off to PyTorch or ONNX Runtime, which are backend engines already written in highly optimized C++ and CUDA.

If you rewrite the "remote control" in Rust, the "engine" (the C++ math library) remains the same, so the speed remains the same.

### How to Actually Speed Up the Process

Since changing the language won't help, you should focus on fixing the code and optimizing the environment.

#### A. Fix the Performance Logic in Your Script (Immediate Win)

There is a performance flaw in the script you provided. Inside your `_process_with_audio_separator` function (which runs inside a loop), you call:

```python
self.separator.load_model()
```

**The Flaw**: If you process a directory of 10 songs, your script re-loads the 2GB+ AI model from disk into RAM for every single song. This wastes 5-10 seconds per file and spikes memory usage.

**The Fix**: Move `load_model()` out of the loop so it happens only once.

```python
def setup_models(self):
    """Configure and load the model immediately"""
    self.instrumental_model = "UVR-MDX-NET-Inst_Main.onnx"  # Updated model name
    self.vocal_model = "Kim_Vocal_2.onnx"  # Updated model name
    
    # Initialize separator here
    from audio_separator.separator import Separator
    self.separator = Separator()
    
    # FIX: Load the model ONCE here, instead of inside the processing loop
    self.separator.load_model(model_filename=self.instrumental_model)

# In _process_with_audio_separator, DELETE the self.separator.load_model() line
```

#### B. Hardware Acceleration (The 50x Boost)

If you are seeing times in the "minutes" range, you are running on a CPU.
- **NVIDIA Users**: Install the CUDA version of PyTorch. The library will detect it and run ~50x faster.
- **Mac Users**: Ensure audio-separator is utilizing CoreML or MPS (Metal Performance Shaders).

#### C. Use a Faster Model

Your script uses `Demucs_v4_hybrid`. This is a high-quality model, but it is computationally heavy.
- **Action**: Change `self.instrumental_model` to `UVR-MDX-NET-Inst_Main.onnx`.
- **Result**: This model is often 2x faster than Demucs with very similar vocal isolation quality.

### Optimization for Apple Silicon (M1/M2/M3)

For an M1/M2/M3 MacBook (Apple Silicon), do not switch to Rust or Go. The bottleneck is not Python; the bottleneck is accessing the Mac's specialized hardware (Neural Engine). Rust and Go have poor support for Apple's CoreML/Metal backends compared to the Python AI ecosystem.

If you optimize your setup for Apple Silicon, you can reduce the processing time from ~3 minutes (CPU) to ~20-40 seconds (GPU/Neural Engine).

#### The Critical Bottlenecks

You currently have three problems slowing you down:
1. Python 3.13 is too new: The hardware-accelerated libraries (onnxruntime-silicon) do not have stable builds for Python 3.13 yet. You are likely running in slow CPU-compatibility mode.
2. The "Reloading" Bug: Your script reloads the 2GB AI model for every single song. On an M1, this kills performance.
3. Wrong Model: Demucs is great but heavy. MDX-Net models are lighter and run natively on the M1 Neural Engine.

#### The Setup (Do not skip)

You must set up a specific environment to unlock the M1's speed.

**Step 1: Install Python 3.10** (The sweet spot for AI libraries)
```bash
brew install python@3.10 ffmpeg
```

**Step 2: Create a Virtual Environment**
```bash
/opt/homebrew/bin/python3.10 -m venv venv
source venv/bin/activate
```

**Step 3: Install the Silicon-Optimized Runtime**
This is the most important step. You need onnxruntime-silicon to talk to the hardware.
```bash
# Install the separator (cpu tag prevents pulling huge Nvidia drivers)
pip install "audio-separator[cpu]"

# Uninstall standard runtime if present, then install the Apple version
pip uninstall onnxruntime onnxruntime-gpu
pip install onnxruntime-silicon
```

## Music Storage

### Recommended Folder Structure:

```
chirp3-karaoke-king/
├── songs/                      # ← STORE YOUR ORIGINAL MUSIC HERE
│   ├── artist_track.mp3
│   └── ...
├── songs-karaoke/               # ← PROCESSED KARAOKE FILES GO HERE
│   ├── artist_track_(Instrumental)_UVR-MDX-NET-Inst_Main.wav
│   ├── Album [Special Edition]/  # ← Subdirectories with special chars supported
│   │   └── track.mp3
│   └── ...
├── songs-tobeprocessed/         # ← RAW FILES WAITING PROCESSING
└── songs.json                  # Track metadata database
```

### How to Organize Your Music:

#### 1. **Original Music Files** → `songs/` folder
This is where you should store your original audio files (MP3, FLAC, WAV):
- Use format: `Artist - Title.mp3` for best results
- The system reads ID3 tags for artist/title information
- Falls back to filename if metadata is missing

#### 2. **Import Your Music**:
```bash
# Import from a directory (supports special characters in folder names)
./03-setup_music.py --files "path/to/Album [Special Edition]/" --artist "Artist Name" --album "Album Name"

# Or if you have them in a folder already
cp /path/to/your/music/*.mp3 songs/
```

#### 3. **Processing Workflow**:
1. Put original files in `songs/` folder
2. Run karaoke maker to create instrumentals:
   ```bash
   ./karaoke_maker.sh -i songs/your_file.flac -o songs-karaoke/
   ```
## Karaoke Processing Methods

Karaoke King supports two vocal separation methods:

### FFmpeg (Default - Fast)
- **Speed**: Instant processing (1-2 seconds per song)
- **Method**: Center-channel removal technique
- **Dependencies**: Only requires FFmpeg (lightweight)
- **Quality**: Good for most center-panned vocals
- **Use Case**: Quick processing, batch jobs, testing

### audio-separator (High Quality)
- **Speed**: 30-60 seconds per song on Apple Silicon
- **Method**: AI-powered deep learning separation
- **Dependencies**: Requires large AI models (~2GB download on first run)
- **Quality**: Excellent separation, handles complex mixes
- **Use Case**: Professional results, challenging vocals

### Usage Examples

```bash
# Fast processing with FFmpeg (default)
./karaoke_maker.sh -i songs/your_file.flac -o songs-karaoke/

# High-quality AI processing
./karaoke_maker.sh -i songs/your_file.flac -o songs-karaoke/ --separator audio-separator

# Batch processing with FFmpeg
./karaoke_maker.sh -i songs/ -o songs-karaoke/

# Batch processing with audio-separator
./karaoke_maker.sh -i songs/ -o songs-karaoke/ --separator audio-separator

# Extract vocals to separate files (optional)
./karaoke_maker.sh -i songs/your_file.flac -o songs-karaoke/ --extract-vocals

# High-quality separation with vocal extraction
./karaoke_maker.sh -i songs/your_file.flac -o songs-karaoke/ --separator audio-separator --extract-vocals
```

### Which Method Should You Use?

| Scenario | Recommended Method |
|----------|-------------------|
| Quick testing | FFmpeg |
| Large batches | FFmpeg |
| Professional recordings | audio-separator |
| Complex instrumentals | audio-separator |
| Most pop/rock songs | Either works well |

### Optional Vocal Extraction

Both methods support optional vocal extraction using the `--extract-vocals` flag:

**Benefits:**
- Create separate vocal and instrumental files
- Useful for remixing, analysis, or vocal practice
- FFmpeg: Instant extraction using center-channel isolation
- audio-separator: High-quality vocal extraction using AI

**Usage:**
```bash
# Basic usage - creates instrumental only
./karaoke_maker.sh -i song.flac -o output/

# With vocal extraction - creates both instrumental and vocals
./karaoke_maker.sh -i song.flac -o output/ --extract-vocals
```

**Output files:**
- `song_instrumental.flac` - Karaoke track (always created)
- `song_vocals.flac` - Isolated vocals (only when --extract-vocals is used)

## Project Structure

```
karaoke-king/
├── main.py              # Flask application server
├── 03-setup_music.py    # Music import and database management
├── setup_music.py       # Legacy music import script
├── karaoke_maker.py     # AI-powered vocal separation for karaoke tracks
├── pyproject.toml       # Project configuration and dependencies
├── requirements.txt     # Legacy requirements file (optional)
├── Dockerfile           # Docker configuration
├── artists_example.sh   # Example batch processing script
├── static/              # Frontend assets
│   ├── audio-processor.js  # Audio manipulation
│   └── style.css        # Styling
├── templates/           # HTML templates
│   └── index.html       # Main game interface
├── songs.json           # Song database (gitignored)
├── songs-karaoke/       # Processed karaoke-ready audio files
├── songs-tobeprocessed/ # Raw audio files awaiting processing (gitignored)
├── leaderboard.json     # Player scores
├── README.md            # Main documentation
├── README_MUSIC_SETUP.md # Music setup guide
├── README_KARAOKE_MAKER.md # Karaoke maker guide
├── quickstart.md        # Quick start guide
└── .uv/                 # uv project cache (gitignored)
...
```

## Troubleshooting

### Google Cloud API Not Enabled

If you see a permission denied error about the Speech-to-Text API:

1. The application will display a direct link to enable the API
2. Click the link and enable the Cloud Speech-to-Text API
3. Wait 2-3 minutes for the changes to propagate
4. Restart the application and try again

**Manual Enable:**
```bash
gcloud services enable speech.googleapis.com
```

### Special Characters in Folder Names

The system now fully supports:
- Brackets: `[192kHz · 24bit]`
- Unicode characters: `·`, `é`, `ñ`, etc.
- Spaces and hyphens
- All common file system characters

### Database Issues

If your database has duplicate entries or corrupted data:

```bash
# Option 1: Clean rebuild
./03-setup_music.py --clean --files "path/to/music/" --artist "Artist"

# Option 2: Remove specific album
./03-setup_music.py --remove-album "Album Name"
```

## Disclaimer & Legal Notice

**⚠️ IMPORTANT: Copyright and Fair Use Notice**

This software is provided for **educational and personal use only**. Users are solely responsible for ensuring they have the legal right to use any audio content with this application.

**What you MUST do:**
- ✅ Purchase music from legitimate sources (Bandcamp, HDTracks, official artist websites, etc.)
- ✅ Use only music you own or have permission to use
- ✅ Ensure compliance with local copyright laws
- ✅ Respect artist rights and intellectual property

**What you MUST NOT do:**
- ❌ Use copyrighted music without proper licensing
- ❌ Distribute or share processed audio files
- ❌ Commercial use without appropriate permissions
- ❌ Violate any applicable copyright laws

**Recommended Legal Sources:**
- [Bandcamp](https://bandcamp.com/) - Direct artist support
- [HDTracks](https://hdtracks.com/) - High-quality downloads
- [7digital](https://www.7digital.com/) - Legal music platform
- [Amazon Music](https://music.amazon.com/) - Licensed content
- Apple Music, Spotify, etc. (check terms for offline use)

The developers assume no responsibility for misuse of this software. By using this application, you agree to comply with all applicable laws and terms of service.
