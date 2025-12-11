# Karaoke King - Quick Start Guide

## 1. Setup Your Music

### Where to store your files:
- **Original music**: Put in `songs/` folder
- **Karaoke files**: Will be created in `songs-karaoke/` folder

### Quick setup:
```bash
# Create folders
mkdir -p songs songs-karaoke

# Copy your music files
cp ~/Music/*.flac songs/

# Import into the system
./03-setup_music.py --files songs/ --artist "Your Artist Name"
```

### Import from folders with special characters (NEW):
```bash
# Works with brackets, unicode, and other special characters
./03-setup_music.py --files "Album [192kHz · 24bit]/" --artist "Artist Name"
```

### Database Management (NEW):
```bash
# Start fresh (clean and rebuild)
./03-setup_music.py --clean --files songs/ --artist "Artist Name"

# Remove specific album
./03-setup_music.py --remove-album "Album Name"
```

## 2. Create Karaoke Tracks

### Choosing a Separator Method

**FFmpeg (Default - Fast):**
- Instant processing (1-2 seconds per song)
- No AI model downloads required
- Works well for most center-panned vocals
- Best for quick processing

**audio-separator (High Quality):**
- AI-powered separation (30-60 seconds per song on Apple Silicon)
- Superior quality for complex mixes
- Requires model download on first run
- Best for professional results

### Process a single file:

```bash
# Fast processing with FFmpeg (default)
./karaoke_maker.sh -i "songs/Your Song.flac" -o songs-karaoke/

# High-quality AI processing
./karaoke_maker.sh -i "songs/Your Song.flac" -o songs-karaoke/ --separator audio-separator
```

### Process entire folder:

```bash
# Fast batch processing
./karaoke_maker.sh -i songs/ -o songs-karaoke/

# High-quality batch processing
./karaoke_maker.sh -i songs/ -o songs-karaoke/ --separator audio-separator
```

### Extract vocals (optional):

By default, only instrumental tracks are created. Use `--extract-vocals` to also save vocals to separate files:

```bash
# Extract vocals with FFmpeg (fast)
./karaoke_maker.sh -i "songs/Your Song.flac" -o songs-karaoke/ --extract-vocals

# Extract vocals with audio-separator (high quality)
./karaoke_maker.sh -i "songs/Your Song.flac" -o songs-karaoke/ --separator audio-separator --extract-vocals

# Batch processing with vocal extraction
./karaoke_maker.sh -i songs/ -o songs-karaoke/ --extract-vocals
```

**Output files:**
- Instrumental: `Artist - Title_instrumental.flac`
- Vocals (when enabled): `Artist - Title_vocals.flac`

## 3. Run the Application

```bash
uv run python main.py
```

Then open: http://localhost:8080

### First-time Google Cloud Setup

If you see an API not enabled error:

1. The app will show you a direct link to enable the Speech-to-Text API
2. Click the link and enable the API in Google Cloud Console
3. Wait a few minutes for changes to propagate
4. Restart the application

## File Naming

- **Original**: `Artist - Title.flac` (in `songs/`)
- **Karaoke (FFmpeg)**: `Artist - Title_instrumental.flac` (in `songs-karaoke/`)
- **Karaoke (audio-separator)**: `Artist - Title_(Instrumental)_UVR-MDX-NET-Inst_Main.flac` (in `songs-karaoke/`)

## Output Format Options

By default, output format matches input format (FLAC→FLAC, MP3→MP3, etc.)

### Override output format:
```bash
# Force all output to MP3 regardless of input format
./karaoke_maker.sh -i songs-original/ -o songs-karaoke/ -f MP3

# Force all output to FLAC regardless of input format
./karaoke_maker.sh -i songs-original/ -o songs-karaoke/ -f FLAC
```

## Separator Comparison

| Feature | FFmpeg | audio-separator |
|---------|--------|-----------------|
| Speed | ⚡ Instant (1-2s) | 🐢 Slow (30-60s) |
| Quality | ✅ Good | ⭐ Excellent |
| Dependencies | Lightweight | Heavy AI models |
| Best For | Quick processing | Professional results |

## Tips

- **FFmpeg is default** - Fast and works for most songs
- **Use audio-separator** when FFmpeg quality isn't sufficient
- For Apple Silicon Macs with audio-separator, use Python 3.10 for best performance
- audio-separator first run will download AI models (takes a few minutes)
- Subsequent audio-separator runs are much faster
- **NEW**: Progress bar is now draggable for easy song navigation
- **NEW**: Skip Intro is disabled by default (enable if needed)
- **NEW**: Folders with special characters (brackets, unicode) are fully supported

## New Features

### User Interface
- **Draggable Progress Bar**: Click and drag to seek anywhere in the song
- **Skip Intro**: Disabled by default, enable to jump -5s before first vocals
- **Touch Support**: Progress bar works on mobile devices too

### Music Setup
- **Special Characters**: Import from folders with `[brackets]`, unicode `·`, etc.
- **Database Cleanup**: `--clean` to start fresh, `--remove-album` for selective removal
- **Better Error Messages**: Clear guidance when Google Cloud API needs enabling

## Need Help?

- See README.md for detailed documentation
- See README_MUSIC_SETUP.md for music import options
- See README_KARAOKE_MAKER.md for karaoke processing options
