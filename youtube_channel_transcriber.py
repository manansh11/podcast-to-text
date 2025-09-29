#!/usr/bin/env python3

import os
import sys
import click
import yt_dlp
from pathlib import Path
import json
from datetime import datetime
from podcast_transcriber import PodcastTranscriber
import re
import time


class YouTubeChannelTranscriber:
    def __init__(self, model_size='base', output_dir='output', audio_only=True):
        self.model_size = model_size
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        self.audio_only = audio_only
        self.transcriber = PodcastTranscriber(model_size=model_size, output_dir=output_dir)
        self.metadata_file = self.output_dir / 'channel_metadata.json'
        self.progress_file = self.output_dir / 'progress.json'
        
    def get_channel_videos(self, channel_url):
        """Extract all video URLs from a YouTube channel."""
        click.echo(f"Fetching video list from channel: {channel_url}")
        
        # Add /videos to channel URL if not present
        if '@' in channel_url and '/videos' not in channel_url:
            channel_url = channel_url.rstrip('/') + '/videos'
        
        ydl_opts = {
            'quiet': True,
            'no_warnings': True,
            'extract_flat': 'in_playlist',
            'playlistend': 1000,  # Limit to prevent infinite loops
        }
        
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            try:
                info = ydl.extract_info(channel_url, download=False)
                
                if 'entries' in info:
                    videos = []
                    for entry in info['entries']:
                        if entry and 'id' in entry:
                            video_url = f"https://www.youtube.com/watch?v={entry['id']}"
                            videos.append({
                                'url': video_url,
                                'title': entry.get('title', 'Unknown'),
                                'id': entry['id'],
                                'duration': entry.get('duration', 0)
                            })
                    
                    channel_name = info.get('channel', info.get('uploader', 'Unknown'))
                    click.echo(f"Found {len(videos)} videos from {channel_name}")
                    
                    metadata = {
                        'channel_name': channel_name,
                        'channel_url': channel_url,
                        'video_count': len(videos),
                        'videos': videos,
                        'fetched_at': datetime.now().isoformat()
                    }
                    
                    with open(self.metadata_file, 'w') as f:
                        json.dump(metadata, f, indent=2)
                    
                    return videos
                else:
                    click.echo("No videos found in channel", err=True)
                    return []
                    
            except Exception as e:
                click.echo(f"Error fetching channel info: {str(e)}", err=True)
                return []
    
    def download_and_transcribe_video(self, video_info, skip_existing=True):
        """Download audio from YouTube video and transcribe it."""
        video_url = video_info['url']
        video_id = video_info['id']
        video_title = self.sanitize_filename(video_info['title'])
        
        output_base = self.output_dir / f"{video_title}_{video_id}"
        
        existing_files = list(self.output_dir.glob(f"{video_title}_{video_id}*"))
        if skip_existing and existing_files:
            click.echo(f"Skipping {video_title} - already transcribed")
            return existing_files[0]
        
        click.echo(f"\nProcessing: {video_title}")
        click.echo(f"URL: {video_url}")
        
        audio_file = self.output_dir / f"temp_{video_id}.mp3"
        
        ydl_opts = {
            'format': 'bestaudio/best',
            'postprocessors': [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'mp3',
                'preferredquality': '192',
            }],
            'outtmpl': str(audio_file.with_suffix('')),
            'quiet': True,
            'no_warnings': True,
        }
        
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                click.echo("Downloading audio...")
                ydl.download([video_url])
            
            click.echo("Transcribing audio...")
            model = self.transcriber.load_model()
            result = model.transcribe(str(audio_file), verbose=False, language='en')
            
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            output_file = self.output_dir / f"{video_title}_{video_id}.md"
            
            content = f"""# {video_info['title']}

**YouTube URL**: {video_url}
**Video ID**: {video_id}
**Duration**: {self.format_duration(video_info['duration'])}
**Transcribed**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
**Model**: Whisper {self.model_size}

---

## Transcript

{result['text']}

---

## Segments

"""
            for segment in result['segments']:
                start_time = self.transcriber.format_timestamp(segment['start'])
                end_time = self.transcriber.format_timestamp(segment['end'])
                content += f"\n**[{start_time} - {end_time}]**\n{segment['text'].strip()}\n"
            
            output_file.write_text(content)
            
            if audio_file.exists():
                audio_file.unlink()
            
            click.echo(f"✓ Transcribed to: {output_file}")
            return output_file
            
        except Exception as e:
            click.echo(f"✗ Error processing {video_title}: {str(e)}", err=True)
            if audio_file.exists():
                audio_file.unlink()
            return None
    
    def sanitize_filename(self, filename):
        """Remove invalid characters from filename."""
        filename = re.sub(r'[<>:"/\\|?*]', '', filename)
        filename = filename.replace(' ', '_')
        return filename[:100]
    
    def format_duration(self, seconds):
        """Format duration in seconds to human readable format."""
        if not seconds:
            return "Unknown"
        hours = seconds // 3600
        minutes = (seconds % 3600) // 60
        if hours > 0:
            return f"{hours}h {minutes}m"
        else:
            return f"{minutes}m"
    
    def load_progress(self):
        """Load progress from file."""
        if self.progress_file.exists():
            with open(self.progress_file, 'r') as f:
                return json.load(f)
        return {'completed': [], 'failed': []}
    
    def save_progress(self, progress):
        """Save progress to file."""
        with open(self.progress_file, 'w') as f:
            json.dump(progress, f, indent=2)
    
    def process_channel(self, channel_url, max_videos=None, skip_existing=True):
        """Process all videos from a YouTube channel."""
        videos = self.get_channel_videos(channel_url)
        
        if not videos:
            click.echo("No videos to process")
            return
        
        if max_videos:
            videos = videos[:max_videos]
            click.echo(f"Processing first {max_videos} videos")
        
        progress = self.load_progress()
        completed_ids = set(progress.get('completed', []))
        
        successful = 0
        failed = 0
        
        for i, video in enumerate(videos, 1):
            if video['id'] in completed_ids and skip_existing:
                click.echo(f"[{i}/{len(videos)}] Skipping {video['title']} - already completed")
                successful += 1
                continue
            
            click.echo(f"\n[{i}/{len(videos)}] Processing video {i} of {len(videos)}")
            
            output_file = self.download_and_transcribe_video(video, skip_existing)
            
            if output_file:
                successful += 1
                progress['completed'].append(video['id'])
            else:
                failed += 1
                if 'failed' not in progress:
                    progress['failed'] = []
                progress['failed'].append(video['id'])
            
            self.save_progress(progress)
            
            if i < len(videos):
                time.sleep(2)
        
        click.echo("\n" + "="*50)
        click.echo(f"Processing complete!")
        click.echo(f"✓ Successful: {successful}")
        click.echo(f"✗ Failed: {failed}")
        
        index_file = self.create_index_file()
        click.echo(f"\nIndex file created: {index_file}")
    
    def create_index_file(self):
        """Create an index file linking to all transcripts."""
        index_file = self.output_dir / "INDEX.md"
        
        if self.metadata_file.exists():
            with open(self.metadata_file, 'r') as f:
                metadata = json.load(f)
        else:
            metadata = {'channel_name': 'Unknown', 'videos': []}
        
        content = f"""# {metadata.get('channel_name', 'YouTube Channel')} Transcripts

Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

## Videos Transcribed

"""
        
        transcript_files = sorted(self.output_dir.glob("*.md"))
        transcript_files = [f for f in transcript_files if f.name not in ['INDEX.md', 'README.md']]
        
        for i, file in enumerate(transcript_files, 1):
            if not file.name.startswith('temp_'):
                content += f"{i}. [{file.stem}](./{file.name})\n"
        
        content += f"\n\nTotal: {len(transcript_files)} transcripts"
        
        index_file.write_text(content)
        return index_file


@click.command()
@click.argument('channel_url')
@click.option('--model', '-m', default='base',
              type=click.Choice(['tiny', 'base', 'small', 'medium', 'large']),
              help='Whisper model size')
@click.option('--output-dir', '-o', default='output',
              help='Output directory for transcripts')
@click.option('--max-videos', '-n', type=int,
              help='Maximum number of videos to process')
@click.option('--no-skip', is_flag=True,
              help='Re-process videos even if already transcribed')
def main(channel_url, model, output_dir, max_videos, no_skip):
    """Transcribe all videos from a YouTube channel."""
    
    click.echo("YouTube Channel Transcriber")
    click.echo("=" * 40)
    
    transcriber = YouTubeChannelTranscriber(
        model_size=model,
        output_dir=output_dir
    )
    
    try:
        transcriber.process_channel(
            channel_url,
            max_videos=max_videos,
            skip_existing=not no_skip
        )
    except KeyboardInterrupt:
        click.echo("\n\nInterrupted by user")
        sys.exit(1)
    except Exception as e:
        click.echo(f"\n✗ Failed: {str(e)}", err=True)
        sys.exit(1)


if __name__ == '__main__':
    main()