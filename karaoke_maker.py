#!/usr/bin/env python3
"""
Karaoke Maker - Optimized for Apple Silicon (M1/M2/M3)
Create karaoke tracks with adjustable vocal reduction levels (0.0-1.0)
Supports multiple separation backends: FFmpeg (fast) and audio-separator (high-quality)
"""

import argparse
import os
import sys
import subprocess
from pathlib import Path
import logging
import time
import signal
import tempfile
import shutil
import gc
import platform
import glob

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(message)s', datefmt='%H:%M:%S')
logger = logging.getLogger(__name__)

class KaraokeMaker:
    def __init__(self, vocal_reduction=0.7, output_dir=None, separator_type='ffmpeg', extract_vocals=False):
        self.vocal_reduction = vocal_reduction  # 0.0 = no reduction, 1.0 = full removal
        self.output_dir = Path(output_dir) if output_dir else None
        self.separator_type = separator_type
        self.extract_vocals = extract_vocals  # Whether to save vocals to separate file
        self.temp_dirs = []  # Track temporary directories for cleanup
        self.current_output_file = None
        self.separator = None
        self.setup_signal_handlers()
        
        # Initialize the appropriate separator
        if separator_type == 'audio-separator':
            self.setup_models()
            self.check_audio_separator_installation()
            self.initialize_separator()
        elif separator_type == 'ffmpeg':
            self.check_ffmpeg()
        else:
            logger.error(f"Unknown separator type: {separator_type}")
            sys.exit(1)
    
    def setup_signal_handlers(self):
        """Setup signal handlers for graceful cleanup"""
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
    
    def _signal_handler(self, signum, frame):
        """Handle Ctrl-C and termination signals"""
        print("\n🛑 Interrupted. Cleaning up...")
        self.cleanup()
        sys.exit(0)
    
    def cleanup(self):
        """Clean up temporary files and directories"""
        for temp_dir in self.temp_dirs:
            try:
                if temp_dir.exists():
                    logger.info(f"🧹 Cleaning up temporary directory: {temp_dir}")
                    shutil.rmtree(temp_dir)
            except Exception as e:
                logger.warning(f"⚠️  Could not clean up {temp_dir}: {e}")
        
        # Clean up any partial output files
        try:
            if hasattr(self, 'current_output_file') and self.current_output_file:
                if self.current_output_file.exists():
                    logger.info(f"🧹 Removing partial output file: {self.current_output_file}")
                    self.current_output_file.unlink()
        except Exception as e:
            logger.warning(f"⚠️  Could not clean up partial output file: {e}")
    
    def create_temp_dir(self):
        """Create a temporary directory and track it for cleanup"""
        temp_dir = Path(tempfile.mkdtemp(prefix="karaoke_maker_"))
        self.temp_dirs.append(temp_dir)
        return temp_dir
    
    def setup_models(self):
        """Configure the models for different separation types"""
        # OPTIMIZATION: Use MDX-Net models for Apple Silicon
        # These run natively on Apple Neural Engine (CoreML) via ONNX
        if platform.processor() == 'arm':
            # Apple Silicon optimization - using actual model names
            self.instrumental_model = "UVR-MDX-NET-Inst_Main.onnx"  # Faster on M1/M2/M3
            logger.info("🍎 Using Apple Silicon optimized models")
        else:
            # Default model for other platforms
            self.instrumental_model = "model_bs_roformer_ep_317_sdr_12.9755.ckpt"
        
        # Model for vocal extraction
        self.vocal_model = "Kim_Vocal_2.onnx"
    
    def initialize_separator(self):
        """Initialize the audio-separator once"""
        try:
            from audio_separator.separator import Separator
            self.separator = Separator()
            logger.info("✅ Audio separator initialized")
        except ImportError as e:
            logger.error(f"❌ audio-separator is required but not found: {e}")
            logger.error("Install with: pip install audio-separator")
            sys.exit(1)
    
    def set_separator_format(self, format_type):
        """Set the output format for the separator"""
        if self.separator and hasattr(self, 'override_output_format'):
            self.separator.output_format = self.override_output_format
            logger.info(f"🎵 Output format set to: {self.override_output_format}")
        elif self.separator:
            self.separator.output_format = format_type
            logger.info(f"🎵 Output format set to: {format_type}")
    
    def apply_format_override(self):
        """Apply format override if specified during initialization"""
        if hasattr(self, 'override_output_format') and self.separator:
            self.separator.output_format = self.override_output_format
            logger.info(f"🎵 Applied format override: {self.override_output_format}")
            return True
        return False
    
    def check_audio_separator_installation(self):
        """Check if audio-separator is properly installed"""
        try:
            from audio_separator.separator import Separator
            logger.info("✅ Using audio-separator for high-quality vocal removal")
            return True
        except ImportError as e:
            logger.error(f"❌ audio-separator is required but not found: {e}")
            logger.error("Install with: pip install audio-separator")
            logger.error("Or install with: pip install --break-system-packages audio-separator")
            sys.exit(1)
    
    def check_ffmpeg(self):
        """Check if ffmpeg is available"""
        try:
            result = subprocess.run(['ffmpeg', '-version'], capture_output=True, text=True)
            if result.returncode == 0:
                logger.info("✅ Using FFmpeg for fast vocal reduction (center-channel removal)")
                return True
        except FileNotFoundError:
            logger.error("❌ FFmpeg not found. Install with: brew install ffmpeg")
            sys.exit(1)
        return False
    
    def extract_vocals_with_ffmpeg(self, input_file, output_dir):
        """Extract vocals using FFmpeg by extracting center channel
        
        This extracts the center-panned content (usually vocals) from a stereo mix.
        """
        try:
            # Determine output format
            output_format = self._get_output_format(input_file)
            output_ext = {
                'FLAC': '.flac',
                'MP3': '.mp3',
                'WAV': '.wav'
            }.get(output_format, '.mp3')
            
            # Build output filename for vocals
            output_path = output_dir / f"{input_file.stem}_vocals{output_ext}"
            
            # Extract center channel (vocals)
            filter_complex = "pan=stereo|c0=c0+c1|c1=c0+c1"
            
            # Build FFmpeg command
            cmd = [
                'ffmpeg',
                '-i', str(input_file),
                '-af', filter_complex,
                '-y',  # Overwrite output file
            ]
            
            # Add codec settings based on format
            if output_format == 'MP3':
                cmd.extend(['-c:a', 'libmp3lame', '-q:a', '2'])
            elif output_format == 'FLAC':
                cmd.extend(['-c:a', 'flac'])
            else:
                cmd.extend(['-c:a', 'pcm_s16le'])
            
            cmd.append(str(output_path))
            
            # Execute FFmpeg
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True
            )
            
            if result.returncode != 0:
                logger.error(f"❌ FFmpeg error: {result.stderr}")
                return None
            
            return output_path
            
        except Exception as e:
            logger.error(f"❌ Error extracting vocals with FFmpeg: {e}")
            return None
    
    def process_with_ffmpeg(self, input_file, output_dir, reduction_level):
        """Process audio file with FFmpeg center-channel removal
        
        This technique works by inverting the center-panned content (usually vocals)
        in a stereo mix. It's fast but has limitations:
        - Only works well with center-panned vocals
        - Doesn't work with mono tracks
        - May affect other center-panned instruments
        """
        try:
            # Determine output format
            output_format = self._get_output_format(input_file)
            output_ext = {
                'FLAC': '.flac',
                'MP3': '.mp3',
                'WAV': '.wav'
            }.get(output_format, '.mp3')
            
            # Build output filename (output_dir is already a Path directory)
            output_path = output_dir / f"{input_file.stem}_instrumental{output_ext}"
            
            if reduction_level >= 0.9:
                # Full instrumental - invert center channel
                filter_complex = "pan=stereo|c0=c0-c1|c1=c1-c0"
            elif reduction_level > 0.0:
                # Partial reduction - mix original with inverted center
                # This reduces but doesn't fully remove vocals
                mix_ratio = reduction_level
                filter_complex = f"[0:a]asplit=2[orig][proc];[proc]pan=stereo|c0=c0-c1|c1=c1-c0[inv];[orig][inv]amix=inputs=2:weights=1-{mix_ratio} {mix_ratio}[out]"
            else:
                # No reduction - just copy
                logger.info(f"📁 Copying: {input_file.name}")
                shutil.copy2(input_file, output_path)
                return output_path
            
            # Build FFmpeg command
            cmd = [
                'ffmpeg',
                '-i', str(input_file),
                '-af', filter_complex,
                '-y',  # Overwrite output file
            ]
            
            # Add codec settings based on format
            if output_format == 'MP3':
                cmd.extend(['-c:a', 'libmp3lame', '-q:a', '2'])
            elif output_format == 'FLAC':
                cmd.extend(['-c:a', 'flac'])
            else:
                cmd.extend(['-c:a', 'pcm_s16le'])
            
            cmd.append(str(output_path))
            
            # Execute FFmpeg
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True
           )
            
            if result.returncode != 0:
                logger.error(f"❌ FFmpeg error: {result.stderr}")
                return None
            
            return output_path
            
        except Exception as e:
            logger.error(f"❌ Error processing with FFmpeg: {e}")
            return None
    
    def process_batch(self, input_path, reduction_level):
        """Process files based on selected separator"""
        files = self._get_files(input_path)
        if not files:
            logger.error("No audio files found.")
            return

        logger.info(f"🚀 Found {len(files)} files. Starting processing...")

        if self.separator_type == 'ffmpeg':
            # FFmpeg processing - direct file by file
            for i, file in enumerate(files, 1):
                logger.info(f"[{i}/{len(files)}] Processing: {file.name}")
                try:
                    output_dir = self._get_output_directory(file)
                    output_file = self.process_with_ffmpeg(file, output_dir, reduction_level)
                    if output_file:
                        logger.info(f"✅ Created: {output_file.name}")
                    
                    # Extract vocals if requested
                    if self.extract_vocals:
                        vocals_file = self.extract_vocals_with_ffmpeg(file, output_dir)
                        if vocals_file:
                            logger.info(f"🎤 Created vocals: {vocals_file.name}")
                except Exception as e:
                    logger.error(f"❌ Error processing {file.name}: {e}")
        
        elif self.separator_type == 'audio-separator':
            # audio-separator batch processing (existing logic)
            # Phase 1: Instrumentals
            if reduction_level >= 0.0:
                self._run_model_pass(files, self.instrumental_model, "Instrumental")

            # Phase 2: Vocals (if needed for mixing OR if extract_vocals is enabled)
            if (reduction_level < 1.0 and reduction_level > 0.0) or self.extract_vocals:
                logger.info("🎤 Phase 2: Extracting Vocals...")
                self._run_model_pass(files, self.vocal_model, "Vocals")
        
        logger.info("✅ All processing complete.")
    
    def _run_model_pass(self, files, model_name, label):
        """Loads a model ONCE, then processes all files (audio-separator only)"""
        logger.info(f"\n⏳ Loading Model into Memory: {model_name}...")
        start_load = time.time()
        
        try:
            self.separator.load_model(model_filename=model_name)
            logger.info(f"⚡ Model loaded in {time.time() - start_load:.1f}s")
        except Exception as e:
            logger.error(f"❌ Failed to load model: {e}")
            # Fallback to default model if optimized one fails
            if model_name != "model_bs_roformer_ep_317_sdr_12.9755.ckpt":
                logger.info("🔄 Trying fallback model...")
                self.separator.load_model(model_filename="model_bs_roformer_ep_317_sdr_12.9755.ckpt")
            else:
                return

        for i, file in enumerate(files, 1):
            logger.info(f"[{i}/{len(files)}] Processing {label}: {file.name}")
            
            try:
                # Calculate output directory preserving directory structure
                output_dir = self._get_output_directory(file)
                
                # Configure output just for this file
                self.separator.output_dir = str(output_dir)
                # Set output format using our new method
                output_format = self._get_output_format(file)
                self.set_separator_format(output_format)
                
                # OPTIMIZATION: Single Stem Output
                self.separator.output_single_stem = label
                
                # Get current working directory
                cwd = Path.cwd()
                
                # Separate the audio
                output = self.separator.separate(str(file))
                
                # Move files from current directory to output directory if needed
                self._move_output_files(file, output_dir, label, output_format)
                
            except Exception as e:
                logger.error(f"   ❌ Error processing {file.name}: {e}")

            # OPTIMIZATION: Explicit Garbage Collection
            gc.collect()
    
    def _move_output_files(self, input_file, output_dir, label, output_format):
        """Move output files from current directory to the correct output directory"""
        # Get the base name without extension
        base_name = input_file.stem
        
        # Determine file extension based on format
        if output_format == 'MP3':
            ext = '.mp3'
        elif output_format == 'FLAC':
            ext = '.flac'
        else:
            ext = '.wav'
        
        # Pattern to match output files
        pattern = f"{base_name}_({label})_*{ext}"
        
        # Search for files in current directory
        cwd = Path.cwd()
        matching_files = list(cwd.glob(pattern))
        
        # Move each matching file to the output directory
        for src_file in matching_files:
            dest_file = output_dir / src_file.name
            try:
                shutil.move(str(src_file), str(dest_file))
                logger.info(f"📁 Moved {src_file.name} to {output_dir}")
            except Exception as e:
                logger.warning(f"⚠️  Could not move {src_file.name}: {e}")
        
        # Clean up unwanted files from vocal model runs
        # When extracting vocals, the vocal model sometimes creates instrumental files we don't want
        if label == "Vocals" and self.extract_vocals:
            # Look for and delete unwanted instrumental files from the vocal model
            vocal_model_name = Path(self.vocal_model).stem  # Get "Kim_Vocal_2" from "Kim_Vocal_2.onnx"
            unwanted_pattern = f"{base_name}_(Instrumental)_{vocal_model_name}*{ext}"
            unwanted_files = list(output_dir.glob(unwanted_pattern))
            for unwanted in unwanted_files:
                try:
                    unwanted.unlink()
                    logger.info(f"🧹 Removed unwanted file: {unwanted.name}")
                except Exception as e:
                    logger.warning(f"⚠️  Could not remove {unwanted.name}: {e}")
    
    def _get_output_directory(self, input_file):
        """Calculate output directory preserving directory structure"""
        # Get the relative path from the base input directory to the file's parent
        base_input_dir = self._base_input_dir
        input_file_path = Path(input_file)
        
        try:
            # Get the directory containing the file relative to base input dir
            rel_dir = input_file_path.parent.relative_to(base_input_dir)
            
            # Create output directory path
            output_dir = self.output_dir / rel_dir
            
            # Create the directory if it doesn't exist
            output_dir.mkdir(parents=True, exist_ok=True)
            
            return output_dir
        except ValueError:
            # If file is not under base_input_dir, just use output_dir
            return self.output_dir
    
    def _get_output_format(self, input_file):
        """Determine output format based on input file extension or override"""
        # Check if format override is specified
        if hasattr(self, 'override_output_format'):
            return self.override_output_format
            
        input_ext = input_file.suffix.lower()
        if input_ext in ['.flac', '.wav']:
            return 'FLAC'
        elif input_ext in ['.mp3', '.m4a']:
            return 'MP3'
        else:
            return 'WAV'  # Default fallback
    
    def _get_files(self, input_path):
        """Get all audio files from input path, including subdirectories"""
        input_path = Path(input_path)
        files = []
        extensions = {'.mp3', '.flac', '.wav', '.m4a', '.aiff'}
        
        if input_path.is_file():
            if input_path.suffix.lower() in extensions:
                self._base_input_dir = input_path.parent
                return [input_path]
            else:
                return []
        elif input_path.is_dir():
            # Store the base input directory for path preservation
            self._base_input_dir = input_path
            # Recursively search for audio files in all subdirectories
            for ext in extensions:
                files.extend(input_path.rglob(f"*{ext}"))
                files.extend(input_path.rglob(f"*{ext.upper()}"))
        
        return sorted(files)
    
    def process_instrumental(self, input_path, output_dir):
        """Process file(s) to create instrumental versions"""
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        
        try:
            if Path(input_path).is_file():
                # Process single file
                files = [Path(input_path)]
                self._get_files(input_path)  # Set base input directory
                if self.separator_type == 'ffmpeg':
                    # FFmpeg processing
                    for file in files:
                        output_dir_path = self._get_output_directory(file)
                        result = self.process_with_ffmpeg(file, output_dir_path, self.vocal_reduction)
                        if result:
                            logger.info(f"✅ Created: {result.name}")
                        
                        # Extract vocals if requested
                        if self.extract_vocals:
                            vocals_result = self.extract_vocals_with_ffmpeg(file, output_dir_path)
                            if vocals_result:
                                logger.info(f"🎤 Created vocals: {vocals_result.name}")
                else:
                    # audio-separator processing
                    self._run_model_pass(files, self.instrumental_model, "Instrumental")
                    # Extract vocals if requested
                    if self.extract_vocals:
                        self._run_model_pass(files, self.vocal_model, "Vocals")
            elif Path(input_path).is_dir():
                # Process all audio files in directory
                self.process_batch(input_path, self.vocal_reduction)
            else:
                logger.error(f"Input path does not exist: {input_path}")
        except KeyboardInterrupt:
            logger.info("🛑 Instrumental processing interrupted by user")
            raise
    
    def process_reduced_vocals(self, input_path, output_dir):
        """Process file(s) to create reduced vocals versions"""
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        
        try:
            if Path(input_path).is_file():
                # Process single file
                files = [Path(input_path)]
                self._get_files(input_path)  # Set base input directory
                if self.separator_type == 'ffmpeg':
                    # FFmpeg can do partial reduction directly
                    for file in files:
                        output_dir_path = self._get_output_directory(file)
                        result = self.process_with_ffmpeg(file, output_dir_path, self.vocal_reduction)
                        if result:
                            logger.info(f"✅ Created: {result.name}")
                        
                        # Extract vocals if requested
                        if self.extract_vocals:
                            vocals_result = self.extract_vocals_with_ffmpeg(file, output_dir_path)
                            if vocals_result:
                                logger.info(f"🎤 Created vocals: {vocals_result.name}")
                else:
                    # audio-separator processing
                    # First get instrumental
                    self._run_model_pass(files, self.instrumental_model, "Instrumental")
                    # Then get vocals (for mixing or if extract_vocals is enabled)
                    self._run_model_pass(files, self.vocal_model, "Vocals")
            elif Path(input_path).is_dir():
                # Process all audio files in directory
                self.process_batch(input_path, self.vocal_reduction)
            else:
                logger.error(f"Input path does not exist: {input_path}")
        except KeyboardInterrupt:
            logger.info("🛑 Reduced vocals processing interrupted by user")
            raise
    
    def copy_original_audio(self, input_path, output_dir):
        """Copy original audio files without processing when reduction is 0.0"""
        input_path = Path(input_path)
        output_dir = Path(output_dir)
        output_dir.mkdir(exist_ok=True)
        
        try:
            if input_path.is_file():
                # Copy single file
                self._copy_single_file(input_path, output_dir)
            elif input_path.is_dir():
                self._base_input_dir = input_path
                # Copy all audio files in directory
                audio_files = list(input_path.rglob("*.mp3")) + list(input_path.rglob("*.flac")) + \
                             list(input_path.rglob("*.MP3")) + list(input_path.rglob("*.FLAC")) + \
                             list(input_path.rglob("*.wav")) + list(input_path.rglob("*.WAV"))
                
                if not audio_files:
                    logger.error(f"No audio files found in {input_path}")
                    return
                
                logger.info(f"Found {len(audio_files)} audio files to copy")
                for i, audio_file in enumerate(audio_files, 1):
                    try:
                        logger.info(f"📁 Copying file {i}/{len(audio_files)}")
                        self._copy_single_file(audio_file, output_dir)
                    except KeyboardInterrupt:
                        logger.info(f"⏹️  Interrupted while copying {audio_file.name}")
                        logger.info(f"📊 Copied {i-1}/{len(audio_files)} files before interruption")
                        raise
            else:
                logger.error(f"Input path does not exist: {input_path}")
        except KeyboardInterrupt:
            logger.info("🛑 Audio copying interrupted by user")
            raise
    
    def _copy_single_file(self, input_file, output_dir):
        """Copy a single file to the output directory preserving structure"""
        try:
            import shutil
            
            # Calculate output directory preserving directory structure
            output_dir_path = self._get_output_directory(input_file)
            
            # Create output file path
            output_file = output_dir_path / input_file.name
            
            # Copy the file
            shutil.copy2(input_file, output_file)
            logger.info(f"✅ Copied: {input_file.name}")
        except Exception as e:
            logger.error(f"Error copying {input_file.name}: {str(e)}")
            sys.exit(1)

def main():
    parser = argparse.ArgumentParser(
        description="Create high-quality karaoke tracks with selectable vocal separation methods. "
                    "Process individual files or entire directories with adjustable vocal reduction levels.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Fast processing with FFmpeg (default)
  %(prog)s -i song.flac -o output/ -r 1.0
  
  # High-quality processing with audio-separator
  %(prog)s -i song.flac -o output/ -r 1.0 --separator audio-separator
  
  # Extract vocals to separate file (optional)
  %(prog)s -i song.flac -o output/ -r 1.0 --extract-vocals
  
  # Process entire album with FFmpeg
  %(prog)s -i album/ -o karaoke/ -r 0.8
  
  # Light vocal reduction for practice
  %(prog)s -i album/ -o karaoke/ -r 0.3 --separator audio-separator
  
  # Keep original audio
  %(prog)s -i "Beats [96kHz · 24bit]/" -o output/ -r 0.0

Separator Methods:
  ffmpeg           - Fast center-channel removal (instant, works for most music)
  audio-separator  - High-quality AI separation (slow, best quality)

Vocal Reduction Levels:
  -r 1.0  - Full instrumental (remove all vocals for pure karaoke)
  -r 0.7  - Heavy reduction (karaoke with faint guide vocals)
  -r 0.5  - Moderate reduction (background vocals audible)
  -r 0.3  - Light reduction (practice with clear vocals)
  -r 0.0  - No reduction (original audio unchanged)

FFmpeg Method:
  Uses center-channel removal technique (pan=stereo|c0=c0-c1|c1=c1-c0)
  Pros: Instant processing, no heavy dependencies
  Cons: Only works well with center-panned vocals, may affect center instruments

audio-separator Method:
  Uses AI models for precise vocal/instrumental separation
  Pros: High quality, works with all vocal types
  Cons: Requires model download, slower processing
        """)
    
    parser.add_argument("-i", "--input", required=True,
                       help="Input file or directory containing audio files. "
                            "Supports FLAC, MP3, and WAV formats. "
                            "Can be a single file or entire directory for batch processing.")
    
    parser.add_argument("-o", "--output", required=True,
                       help="Output directory where processed files will be saved. "
                            "Directory will be created if it doesn't exist.")
    
    parser.add_argument("-r", "--reduction", type=float, default=1.0,
                       help="Vocal reduction level (0.0-1.0, default: 1.0):\n"
                            "  1.0 = Full removal (pure instrumental)\n"
                            "  0.7 = Heavy reduction (karaoke with guide vocals)\n"
                            "  0.5 = Moderate reduction (background vocals)\n"
                            "  0.3 = Light reduction (practice with clear vocals)\n"
                            "  0.0 = No reduction (original audio)")
    
    parser.add_argument("-s", "--separator", type=str, default='ffmpeg',
                       choices=['ffmpeg', 'audio-separator'],
                       help="Vocal separation method (default: ffmpeg):\n"
                            "  ffmpeg = Fast center-channel removal\n"
                            "  audio-separator = High-quality AI separation")
    
    parser.add_argument("-f", "--format", type=str, default=None,
                       help="Override output format (FLAC, MP3, or WAV). "
                            "Default: matches input format (FLAC→FLAC, MP3→MP3, WAV→WAV)")
    
    parser.add_argument("--extract-vocals", action="store_true",
                       help="Extract vocals to a separate file (not enabled by default). "
                            "Creates a vocals file alongside the instrumental track.")
    
    args = parser.parse_args()
    
    # Validate reduction level
    if not 0.0 <= args.reduction <= 1.0:
        logger.error("Reduction level must be between 0.0 and 1.0")
        sys.exit(1)
    
    # Hardware check
    if platform.processor() != 'arm' and args.separator == 'audio-separator':
        logger.warning("⚠️  Not running on Apple Silicon? Performance might be slow.")
    
    # Log vocal extraction if enabled
    if args.extract_vocals:
        logger.info("🎤 Vocal extraction enabled - vocals will be saved to separate files")
    
    # Create karaoke maker instance with specified reduction level and separator
    karaoke_maker = KaraokeMaker(
        vocal_reduction=args.reduction, 
        output_dir=args.output,
        separator_type=args.separator,
        extract_vocals=args.extract_vocals
    )
    
    # Override output format if specified
    if args.format:
        karaoke_maker.override_output_format = args.format.upper()
        # Apply format override immediately after setting it
        karaoke_maker.apply_format_override()
    
    try:
        # Process based on reduction level
        if args.reduction >= 0.9:
            logger.info(f"🎵 Creating instrumental tracks (reduction: {args.reduction:.0%})...")
            karaoke_maker.process_instrumental(args.input, args.output)
            logger.info("✅ Instrumental processing completed!")
        elif args.reduction > 0.0:
            logger.info(f"🎤 Creating reduced vocals tracks (reduction: {args.reduction:.0%})...")
            karaoke_maker.process_reduced_vocals(args.input, args.output)
            logger.info("✅ Reduced vocals processing completed!")
        else:
            logger.info(f"🎶 Copying original audio files (no reduction: {args.reduction:.0%})...")
            karaoke_maker.copy_original_audio(args.input, args.output)
            logger.info("✅ Audio copying completed!")
        
        logger.info(f"📁 Output saved to: {args.output}")
        
    except KeyboardInterrupt:
        logger.info("\n🛑 Processing interrupted by user")
        logger.info("🧹 Cleaning up temporary files...")
        karaoke_maker.cleanup()
        logger.info("👋 Goodbye!")
        sys.exit(130)  # Standard exit code for Ctrl-C
    except Exception as e:
        logger.error(f"❌ Error: {e}")
        karaoke_maker.cleanup()
        sys.exit(1)
    finally:
        # Always cleanup on exit
        karaoke_maker.cleanup()

if __name__ == "__main__":
    main()
