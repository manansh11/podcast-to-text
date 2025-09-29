# Product Requirements Document: Podcast to Text Converter

## Overview
A free, open-source tool to convert podcast audio files (MP3) hosted online into text formats (.md or .txt) suitable for LLM consumption.

## Problem Statement
- Podcasts contain valuable information that's locked in audio format
- LLMs can't directly process audio files
- Existing transcription services are expensive
- Need a free, code-based solution for converting podcasts to text

## Goals
1. Download MP3 files from URLs
2. Transcribe audio to text using free/open-source tools
3. Format output for LLM consumption
4. Support batch processing of multiple episodes
5. Clean and structure the transcribed text

## Technical Approach

### Core Technologies
- **Language**: Python (extensive audio/ML libraries)
- **Speech Recognition**: OpenAI Whisper (free, runs locally)
- **Audio Processing**: pydub, ffmpeg
- **Text Formatting**: Markdown generation
- **Download**: requests/yt-dlp for various sources

### Key Features
1. **Input Methods**
   - Direct MP3 URL
   - RSS feed parsing
   - Batch URL list

2. **Transcription**
   - Local processing using Whisper
   - Multiple model sizes (base, small, medium, large)
   - Speaker diarization (stretch goal)
   - Timestamp preservation

3. **Output Formats**
   - Markdown with metadata
   - Plain text
   - Structured JSON (optional)
   - Chapter/segment detection

4. **Processing Pipeline**
   - Download audio
   - Convert to optimal format
   - Transcribe with Whisper
   - Post-process text (clean up, format)
   - Add metadata (title, date, speakers)
   - Save output

## Non-Functional Requirements
- **Performance**: Process 1-hour podcast in <10 minutes on consumer hardware
- **Accuracy**: 90%+ transcription accuracy with good audio
- **Resource Usage**: Configurable model size based on available RAM/GPU
- **Reliability**: Resume capability for interrupted processing
- **Usability**: Simple CLI interface

## Implementation Phases

### Phase 1: MVP (Core Functionality)
- [ ] Setup project structure
- [ ] Implement MP3 download from URL
- [ ] Integrate Whisper for transcription
- [ ] Basic text output (.txt format)
- [ ] Simple CLI interface

### Phase 2: Enhanced Features
- [ ] Markdown formatting with metadata
- [ ] RSS feed support
- [ ] Batch processing
- [ ] Progress tracking
- [ ] Error handling and retry logic

### Phase 3: Advanced Features
- [ ] Speaker diarization
- [ ] Chapter detection
- [ ] Text cleaning and formatting
- [ ] Configuration file support
- [ ] GPU acceleration support

## Success Metrics
- Successfully transcribe podcasts without paid APIs
- Process standard 1-hour podcast in reasonable time
- Produce readable, LLM-friendly output
- Handle various audio qualities and formats

## Constraints
- No paid services or APIs
- Must run locally
- Cross-platform compatibility (Windows, Mac, Linux)
- Minimal dependencies

## Open Questions
- Optimal Whisper model size for speed/accuracy tradeoff?
- How to handle multiple speakers effectively?
- Best approach for chapter/topic detection?
- Storage strategy for processed files?