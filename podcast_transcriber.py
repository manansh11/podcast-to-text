#!/usr/bin/env python3

import os
import sys
import whisper
import click
from pathlib import Path
import requests
from tqdm import tqdm
from urllib.parse import urlparse
import tempfile
import json
from datetime import datetime
import yt_dlp


class PodcastTranscriber:
    def __init__(self, model_size='base', output_dir='output'):
        self.model_size = model_size
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        self.model = None
        self.temp_dir = Path(tempfile.mkdtemp())
        self.video_title = None
        self.video_id = None
        
    def load_model(self):
        if not self.model:
            click.echo(f"Loading Whisper model: {self.model_size}")
            self.model = whisper.load_model(self.model_size)
        return self.model
    
    def download_audio(self, url):
        click.echo(f"Downloading audio from: {url}")
        
        if 'youtube.com' in url or 'youtu.be' in url:
            return self.download_youtube_audio(url)
        else:
            parsed_url = urlparse(url)
            filename = os.path.basename(parsed_url.path) or 'podcast.mp3'
            
            if not filename.endswith('.mp3'):
                filename += '.mp3'
            
            filepath = self.temp_dir / filename
            
            response = requests.get(url, stream=True)
            response.raise_for_status()
            
            total_size = int(response.headers.get('content-length', 0))
            
            with open(filepath, 'wb') as f:
                with tqdm(total=total_size, unit='B', unit_scale=True, desc="Downloading") as pbar:
                    for chunk in response.iter_content(chunk_size=8192):
                        f.write(chunk)
                        pbar.update(len(chunk))
            
            return filepath
    
    def download_youtube_audio(self, url):
        """Download audio from YouTube video."""
        click.echo("Detected YouTube URL, downloading audio...")
        
        audio_file = self.temp_dir / "youtube_audio.mp3"
        
        ydl_opts = {
            'format': 'bestaudio/best',
            'postprocessors': [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'mp3',
                'preferredquality': '192',
            }],
            'outtmpl': str(audio_file.with_suffix('')),
            'quiet': False,
            'no_warnings': True,
        }
        
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            self.video_title = info.get('title', 'Unknown Title')
            self.video_id = info.get('id', '')
        
        return audio_file
    
    def transcribe(self, audio_path):
        click.echo(f"Transcribing audio: {audio_path}")
        
        model = self.load_model()
        
        result = model.transcribe(
            str(audio_path),
            verbose=True,
            language='en'
        )
        
        return result
    
    def save_transcript(self, transcript, source_url, output_format='md'):
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        # Use video title if available (from YouTube), otherwise use URL filename
        if self.video_title:
            # Clean the title for use as filename
            import re
            base_name = re.sub(r'[<>:"/\\|?*]', '', self.video_title)
            base_name = base_name.replace(' ', '_')[:100]  # Limit length
            if self.video_id:
                base_name = f"{base_name}_{self.video_id}"
        else:
            parsed_url = urlparse(source_url)
            base_name = os.path.basename(parsed_url.path).replace('.mp3', '') or 'podcast'
        
        if output_format == 'md':
            filename = f"{base_name}.md"  # Removed timestamp for cleaner names
            filepath = self.output_dir / filename
            
            # Add title to the markdown if available
            title = self.video_title if self.video_title else "Podcast Transcript"
            content = f"""# {title}

**Source URL**: {source_url}
**Transcribed**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
**Model**: Whisper {self.model_size}

---

## Transcript

{transcript['text']}

---

## Segments

"""
            for segment in transcript['segments']:
                start_time = self.format_timestamp(segment['start'])
                end_time = self.format_timestamp(segment['end'])
                content += f"\n**[{start_time} - {end_time}]**\n{segment['text'].strip()}\n"
            
            filepath.write_text(content)
            
        elif output_format == 'txt':
            filename = f"{base_name}.txt"
            filepath = self.output_dir / filename
            filepath.write_text(transcript['text'])
        
        elif output_format == 'json':
            filename = f"{base_name}.json"
            filepath = self.output_dir / filename
            
            output_data = {
                'source_url': source_url,
                'transcribed_at': datetime.now().isoformat(),
                'model': f'whisper-{self.model_size}',
                'text': transcript['text'],
                'segments': transcript['segments']
            }
            
            with open(filepath, 'w') as f:
                json.dump(output_data, f, indent=2)
        
        click.echo(f"Transcript saved to: {filepath}")
        return filepath
    
    def format_timestamp(self, seconds):
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        seconds = int(seconds % 60)
        
        if hours > 0:
            return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
        else:
            return f"{minutes:02d}:{seconds:02d}"
    
    def process_url(self, url, output_format='md'):
        try:
            audio_path = self.download_audio(url)
            
            transcript = self.transcribe(audio_path)
            
            output_path = self.save_transcript(transcript, url, output_format)
            
            audio_path.unlink()
            
            return output_path
            
        except Exception as e:
            click.echo(f"Error processing {url}: {str(e)}", err=True)
            raise
    
    def cleanup(self):
        if self.temp_dir.exists():
            for file in self.temp_dir.iterdir():
                file.unlink()
            self.temp_dir.rmdir()


@click.command()
@click.argument('url')
@click.option('--model', '-m', default='base', 
              type=click.Choice(['tiny', 'base', 'small', 'medium', 'large']),
              help='Whisper model size')
@click.option('--output-dir', '-o', default='output',
              help='Output directory for transcripts')
@click.option('--format', '-f', default='md',
              type=click.Choice(['md', 'txt', 'json']),
              help='Output format')
def main(url, model, output_dir, format):
    """Convert podcast MP3 URLs to text transcripts using Whisper."""
    
    click.echo(f"Podcast to Text Converter")
    click.echo(f"=" * 40)
    
    transcriber = PodcastTranscriber(model_size=model, output_dir=output_dir)
    
    try:
        output_path = transcriber.process_url(url, output_format=format)
        click.echo(f"\n✓ Success! Transcript saved to: {output_path}")
    except KeyboardInterrupt:
        click.echo("\n\nInterrupted by user")
        sys.exit(1)
    except Exception as e:
        click.echo(f"\n✗ Failed: {str(e)}", err=True)
        sys.exit(1)
    finally:
        transcriber.cleanup()


if __name__ == '__main__':
    main()