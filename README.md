# Podcast to Text Converter

A free, open-source tool to convert podcast MP3 files and YouTube videos into text transcripts using OpenAI's Whisper model.

## Features

- Download MP3 files from any URL
- **Download and transcribe YouTube videos**
- **Process entire YouTube channels**
- **Batch processing of multiple URLs**
- Transcribe using Whisper (runs locally, no API costs)
- Multiple output formats (Markdown, Plain Text, JSON)
- Configurable model sizes for speed/accuracy tradeoff
- Timestamp preservation in transcripts
- Progress tracking and resume capability

## Installation

1. Clone this repository:
```bash
git clone <repo-url>
cd podcast_to_text
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Install ffmpeg (required for audio processing):
- **macOS**: `brew install ffmpeg`
- **Ubuntu/Debian**: `sudo apt update && sudo apt install ffmpeg`
- **Windows**: Download from [ffmpeg.org](https://ffmpeg.org/download.html)

## Usage

### Single Podcast/Video
```bash
# Transcribe a podcast MP3
python podcast_transcriber.py https://example.com/podcast.mp3

# Transcribe a YouTube video
python podcast_transcriber.py https://www.youtube.com/watch?v=VIDEO_ID

# Use a larger model for better accuracy
python podcast_transcriber.py https://example.com/podcast.mp3 --model medium
```

### YouTube Channel (All Videos)
```bash
# Transcribe all videos from a YouTube channel
python youtube_channel_transcriber.py https://www.youtube.com/@channelname

# Process only first 10 videos
python youtube_channel_transcriber.py https://www.youtube.com/@channelname --max-videos 10

# Use medium model for better quality
python youtube_channel_transcriber.py https://www.youtube.com/@channelname --model medium
```

### Batch Processing
```bash
# Process multiple URLs from a file (one URL per line)
python batch_transcriber.py urls.txt

# Process multiple URLs directly
python batch_transcriber.py "url1.mp3,url2.mp3,url3.mp3"

# With custom settings
python batch_transcriber.py urls.txt --model medium --format json
```

## Model Sizes

Choose based on your hardware and accuracy needs:

| Model  | Size  | VRAM | Speed   | Accuracy |
|--------|-------|------|---------|----------|
| tiny   | 39M   | ~1GB | Fastest | Base     |
| base   | 74M   | ~1GB | Fast    | Good     |
| small  | 244M  | ~2GB | Medium  | Better   |
| medium | 769M  | ~5GB | Slow    | Great    |
| large  | 1550M | ~10GB| Slowest | Best     |

## Output Formats

- **Markdown (.md)**: Includes metadata, timestamps, and formatted segments
- **Plain Text (.txt)**: Simple text output for direct LLM consumption
- **JSON (.json)**: Structured data with full segment information

## Examples

### Transcribe Joe Hudson's YouTube Channel
```bash
# Transcribe all videos from Joe Hudson's channel
python youtube_channel_transcriber.py https://www.youtube.com/@joehudson

# Or if you have the channel URL
python youtube_channel_transcriber.py https://www.youtube.com/c/JoeHudson

# Process with better accuracy (slower)
python youtube_channel_transcriber.py https://www.youtube.com/@joehudson --model medium

# Process only first 5 videos as a test
python youtube_channel_transcriber.py https://www.youtube.com/@joehudson --max-videos 5
```

### Batch Process Multiple Podcasts
Create a file `urls.txt`:
```
https://example.com/episode1.mp3
https://www.youtube.com/watch?v=abc123
https://example.com/episode2.mp3
```

Then run:
```bash
python batch_transcriber.py urls.txt
```

## System Requirements

- Python 3.8+
- 4GB+ RAM (more for larger models)
- ffmpeg installed
- Internet connection for downloading podcasts
- GPU optional but recommended for faster processing

## Troubleshooting

1. **ffmpeg not found**: Make sure ffmpeg is installed and in your PATH
2. **Out of memory**: Use a smaller model (tiny or base)
3. **Slow transcription**: Use a smaller model or enable GPU acceleration
4. **Download fails**: Check URL accessibility and internet connection

## Script Options

### podcast_transcriber.py
- `--model/-m`: Whisper model size (tiny, base, small, medium, large)
- `--output-dir/-o`: Output directory (default: output)
- `--format/-f`: Output format (md, txt, json)

### youtube_channel_transcriber.py
- `--model/-m`: Whisper model size
- `--output-dir/-o`: Output directory
- `--max-videos/-n`: Maximum number of videos to process
- `--no-skip`: Re-process videos even if already transcribed

### batch_transcriber.py
- `--model/-m`: Whisper model size
- `--output-dir/-o`: Output directory
- `--format/-f`: Output format
- `--no-skip`: Re-process URLs even if completed
- `--delay/-d`: Delay between processing URLs (seconds)

## Next Steps

See PRD.md for planned features including:
- RSS feed support
- Speaker diarization
- Chapter detection
- Enhanced error recovery

## License

MIT