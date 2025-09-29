#!/usr/bin/env python3

import os
import sys
import click
from pathlib import Path
import json
from datetime import datetime
from podcast_transcriber import PodcastTranscriber
import time


class BatchTranscriber:
    def __init__(self, model_size='base', output_dir='output'):
        self.model_size = model_size
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        self.transcriber = PodcastTranscriber(model_size=model_size, output_dir=output_dir)
        self.progress_file = self.output_dir / 'batch_progress.json'
        
    def read_urls_from_file(self, file_path):
        """Read URLs from a text file (one per line)."""
        urls = []
        with open(file_path, 'r') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#'):
                    urls.append(line)
        return urls
    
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
    
    def process_batch(self, urls, output_format='md', skip_existing=True, delay=2):
        """Process a batch of URLs."""
        click.echo(f"Processing {len(urls)} URLs")
        click.echo("=" * 40)
        
        progress = self.load_progress()
        completed_urls = set(progress.get('completed', []))
        
        successful = 0
        failed = 0
        skipped = 0
        
        for i, url in enumerate(urls, 1):
            if url in completed_urls and skip_existing:
                click.echo(f"[{i}/{len(urls)}] Skipping {url} - already completed")
                skipped += 1
                continue
            
            click.echo(f"\n[{i}/{len(urls)}] Processing: {url}")
            
            try:
                output_path = self.transcriber.process_url(url, output_format=output_format)
                successful += 1
                progress['completed'].append(url)
                click.echo(f"✓ Success: {output_path}")
            except Exception as e:
                failed += 1
                progress['failed'].append({
                    'url': url,
                    'error': str(e),
                    'timestamp': datetime.now().isoformat()
                })
                click.echo(f"✗ Failed: {str(e)}", err=True)
            
            self.save_progress(progress)
            
            if i < len(urls):
                time.sleep(delay)
        
        self.transcriber.cleanup()
        
        click.echo("\n" + "=" * 50)
        click.echo(f"Batch processing complete!")
        click.echo(f"✓ Successful: {successful}")
        click.echo(f"✗ Failed: {failed}")
        click.echo(f"⊝ Skipped: {skipped}")
        
        self.create_batch_report(progress)
    
    def create_batch_report(self, progress):
        """Create a report of the batch processing."""
        report_file = self.output_dir / f"batch_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
        
        content = f"""# Batch Processing Report

Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

## Summary

- Total Completed: {len(progress.get('completed', []))}
- Total Failed: {len(progress.get('failed', []))}

## Completed URLs

"""
        for url in progress.get('completed', []):
            content += f"- ✓ {url}\n"
        
        if progress.get('failed'):
            content += "\n## Failed URLs\n\n"
            for item in progress.get('failed', []):
                content += f"- ✗ {item['url']}\n"
                content += f"  - Error: {item['error']}\n"
                content += f"  - Time: {item.get('timestamp', 'Unknown')}\n\n"
        
        report_file.write_text(content)
        click.echo(f"\nReport saved to: {report_file}")


@click.command()
@click.argument('input_source')
@click.option('--model', '-m', default='base',
              type=click.Choice(['tiny', 'base', 'small', 'medium', 'large']),
              help='Whisper model size')
@click.option('--output-dir', '-o', default='output',
              help='Output directory for transcripts')
@click.option('--format', '-f', default='md',
              type=click.Choice(['md', 'txt', 'json']),
              help='Output format')
@click.option('--no-skip', is_flag=True,
              help='Re-process URLs even if already completed')
@click.option('--delay', '-d', default=2, type=int,
              help='Delay in seconds between processing URLs')
def main(input_source, model, output_dir, format, no_skip, delay):
    """Process multiple podcast/video URLs in batch.
    
    INPUT_SOURCE can be:
    - A text file with URLs (one per line)
    - Multiple URLs separated by commas
    """
    
    click.echo("Batch Podcast/Video Transcriber")
    click.echo("=" * 40)
    
    urls = []
    
    if os.path.isfile(input_source):
        click.echo(f"Reading URLs from file: {input_source}")
        batch_transcriber = BatchTranscriber(model_size=model, output_dir=output_dir)
        urls = batch_transcriber.read_urls_from_file(input_source)
    else:
        urls = [url.strip() for url in input_source.split(',')]
        batch_transcriber = BatchTranscriber(model_size=model, output_dir=output_dir)
    
    if not urls:
        click.echo("No URLs provided", err=True)
        sys.exit(1)
    
    try:
        batch_transcriber.process_batch(
            urls,
            output_format=format,
            skip_existing=not no_skip,
            delay=delay
        )
    except KeyboardInterrupt:
        click.echo("\n\nInterrupted by user")
        sys.exit(1)
    except Exception as e:
        click.echo(f"\n✗ Failed: {str(e)}", err=True)
        sys.exit(1)


if __name__ == '__main__':
    main()