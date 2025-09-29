#!/usr/bin/env python3

import os
import sys
import click
import yt_dlp
from pathlib import Path
import json
from datetime import datetime
from podcast_transcriber import PodcastTranscriber
import concurrent.futures
import multiprocessing
from functools import partial


class ParallelChannelTranscriber:
    def __init__(self, model_size='base', output_dir='output', num_workers=None):
        self.model_size = model_size
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        self.num_workers = num_workers or multiprocessing.cpu_count() // 2
        self.metadata_file = self.output_dir / 'channel_metadata.json'
        self.progress_file = self.output_dir / 'parallel_progress.json'
        
    def get_channel_videos(self, channel_url):
        """Extract all video URLs from a YouTube channel."""
        click.echo(f"Fetching video list from channel: {channel_url}")
        
        if '@' in channel_url and '/videos' not in channel_url:
            channel_url = channel_url.rstrip('/') + '/videos'
        
        ydl_opts = {
            'quiet': True,
            'no_warnings': True,
            'extract_flat': 'in_playlist',
            'playlistend': 1000,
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
    
    def process_single_video(self, video_info, skip_existing=True):
        """Process a single video - designed to be run in parallel."""
        import re
        
        video_url = video_info['url']
        video_id = video_info['id']
        video_title = re.sub(r'[<>:"/\\|?*]', '', video_info['title'])
        video_title = video_title.replace(' ', '_')[:100]
        
        output_file = self.output_dir / f"{video_title}_{video_id}.md"
        
        # Check if already processed
        if skip_existing and output_file.exists():
            return {'status': 'skipped', 'video_id': video_id, 'file': str(output_file)}
        
        try:
            # Create a new transcriber instance for this worker
            transcriber = PodcastTranscriber(
                model_size=self.model_size, 
                output_dir=str(self.output_dir)
            )
            
            # Process the video
            output_path = transcriber.process_url(video_url, output_format='md')
            transcriber.cleanup()
            
            return {
                'status': 'success', 
                'video_id': video_id, 
                'file': str(output_path)
            }
            
        except Exception as e:
            return {
                'status': 'failed', 
                'video_id': video_id, 
                'error': str(e)
            }
    
    def load_progress(self):
        """Load progress from file."""
        if self.progress_file.exists():
            with open(self.progress_file, 'r') as f:
                return json.load(f)
        return {'completed': [], 'failed': [], 'skipped': []}
    
    def save_progress(self, progress):
        """Save progress to file."""
        with open(self.progress_file, 'w') as f:
            json.dump(progress, f, indent=2)
    
    def process_channel_parallel(self, channel_url, max_videos=None, skip_existing=True):
        """Process all videos from a channel in parallel."""
        videos = self.get_channel_videos(channel_url)
        
        if not videos:
            click.echo("No videos to process")
            return
        
        if max_videos:
            videos = videos[:max_videos]
            click.echo(f"Processing first {max_videos} videos")
        
        click.echo(f"\nStarting parallel processing with {self.num_workers} workers")
        click.echo("=" * 50)
        
        progress = self.load_progress()
        results = {'success': 0, 'failed': 0, 'skipped': 0}
        
        # Create progress bar
        from tqdm import tqdm
        
        # Process videos in parallel
        with concurrent.futures.ProcessPoolExecutor(max_workers=self.num_workers) as executor:
            # Submit all tasks
            process_func = partial(self.process_single_video, skip_existing=skip_existing)
            
            # Map futures to video info for better tracking
            future_to_video = {
                executor.submit(process_func, video): video 
                for video in videos
            }
            
            # Process completed futures with progress bar
            with tqdm(total=len(videos), desc="Processing videos") as pbar:
                for future in concurrent.futures.as_completed(future_to_video):
                    video = future_to_video[future]
                    
                    try:
                        result = future.result(timeout=600)  # 10 min timeout per video
                        
                        if result['status'] == 'success':
                            results['success'] += 1
                            progress['completed'].append(result['video_id'])
                            tqdm.write(f"✓ Completed: {video['title']}")
                        elif result['status'] == 'skipped':
                            results['skipped'] += 1
                            progress.setdefault('skipped', []).append(result['video_id'])
                            tqdm.write(f"⊝ Skipped: {video['title']}")
                        else:
                            results['failed'] += 1
                            progress['failed'].append({
                                'video_id': result['video_id'],
                                'error': result.get('error', 'Unknown error')
                            })
                            tqdm.write(f"✗ Failed: {video['title']}")
                        
                        # Save progress after each video
                        self.save_progress(progress)
                        
                    except concurrent.futures.TimeoutError:
                        results['failed'] += 1
                        tqdm.write(f"✗ Timeout: {video['title']}")
                    except Exception as e:
                        results['failed'] += 1
                        tqdm.write(f"✗ Error: {video['title']} - {str(e)}")
                    
                    pbar.update(1)
        
        click.echo("\n" + "=" * 50)
        click.echo(f"Processing complete!")
        click.echo(f"✓ Successful: {results['success']}")
        click.echo(f"✗ Failed: {results['failed']}")
        click.echo(f"⊝ Skipped: {results['skipped']}")
        
        self.create_index_file()
    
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
Processed with {self.num_workers} parallel workers

## Videos Transcribed

"""
        
        transcript_files = sorted(self.output_dir.glob("*.md"))
        transcript_files = [f for f in transcript_files if f.name not in ['INDEX.md', 'README.md']]
        
        for i, file in enumerate(transcript_files, 1):
            content += f"{i}. [{file.stem}](./{file.name})\n"
        
        content += f"\n\nTotal: {len(transcript_files)} transcripts"
        
        index_file.write_text(content)
        click.echo(f"\nIndex file created: {index_file}")


@click.command()
@click.argument('channel_url')
@click.option('--model', '-m', default='base',
              type=click.Choice(['tiny', 'base', 'small', 'medium', 'large']),
              help='Whisper model size')
@click.option('--output-dir', '-o', default='output',
              help='Output directory for transcripts')
@click.option('--max-videos', '-n', type=int,
              help='Maximum number of videos to process')
@click.option('--workers', '-w', type=int,
              help='Number of parallel workers (default: CPU cores / 2)')
@click.option('--no-skip', is_flag=True,
              help='Re-process videos even if already transcribed')
def main(channel_url, model, output_dir, max_videos, workers, no_skip):
    """Transcribe YouTube channel videos in parallel for faster processing."""
    
    click.echo("Parallel YouTube Channel Transcriber")
    click.echo("=" * 40)
    
    if not workers:
        workers = min(multiprocessing.cpu_count() // 2, 4)  # Default: half CPUs, max 4
        click.echo(f"Using {workers} parallel workers")
    
    transcriber = ParallelChannelTranscriber(
        model_size=model,
        output_dir=output_dir,
        num_workers=workers
    )
    
    try:
        transcriber.process_channel_parallel(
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