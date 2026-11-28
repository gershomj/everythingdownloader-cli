import argparse
import csv
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

import requests
from bs4 import BeautifulSoup
import yt_dlp
from yt_dlp.utils import DownloadError


def detect_file_type(url):
    try:
        parsed = urlsplit(url)
        host = parsed.hostname
    except ValueError:
        return 'unknown'
    if parsed.scheme not in ('http', 'https') or not host:
        return 'unknown'
    path = parsed.path.rstrip('/')
    if host == 'open.spotify.com':
        if path.startswith('/track/'):
            return 'spotify_track'
        if path.startswith('/playlist/'):
            return 'spotify_playlist'
    if host == 'youtube.com' or host.endswith('.youtube.com'):
        if path == '/playlist':
            return 'youtube_playlist'
        if path == '/watch' or path.startswith(('/shorts/', '/live/')):
            return 'youtube_video'
    if host in ('youtu.be', 'www.youtu.be') and path:
        return 'youtube_video'
    return 'website'


def download_webpage(url, output_dir):
    response = requests.get(url, timeout=(10, 30))
    response.raise_for_status()
    soup = BeautifulSoup(response.text, 'html.parser')
    title = soup.title.get_text(' ', strip=True) if soup.title else ''
    name = re.sub(r'[^\w. -]+', '_', title).strip(' .')[:100].rstrip(' .') or 'webpage'
    # Never overwrite a prior snapshot, including one with the same title.
    for suffix in range(10000):
        file_path = Path(output_dir) / (f'{name}-{suffix}.html' if suffix else f'{name}.html')
        try:
            with file_path.open('x', encoding='utf-8') as output:
                output.write(response.text)
        except FileExistsError:
            continue
        print(f'Saved HTML to {file_path}')
        return
    raise OSError('Too many snapshots with the same page title')


def download_video(url, output_dir):
    options = {
        'outtmpl': str(Path(output_dir) / '%(title)s.%(ext)s'),
        'format': 'bestvideo+bestaudio/best',
        'merge_output_format': 'mp4',
        'postprocessors': [{'key': 'FFmpegVideoConvertor', 'preferedformat': 'mp4'}],
        'noplaylist': detect_file_type(url) != 'youtube_playlist',
        'socket_timeout': 30,
        'overwrites': False,
    }
    with yt_dlp.YoutubeDL(options) as downloader:
        if downloader.download([url]) != 0:
            raise RuntimeError('yt-dlp did not complete the download')


def download_music_spotify(url, output_dir):
    subprocess.run([sys.executable, '-m', 'spotdl', 'download', url,
                    '--output', str(Path(output_dir) / '{artists} - {title}.{output-ext}')],
                   check=True)


def download_file_with_check(url, output_dir):
    kind = detect_file_type(url)
    if kind in ('spotify_track', 'spotify_playlist'):
        download_music_spotify(url, output_dir)
    elif kind in ('youtube_video', 'youtube_playlist'):
        download_video(url, output_dir)
    elif kind == 'website':
        download_webpage(url, output_dir)
    else:
        raise ValueError('Expected an HTTP or HTTPS URL')


def load_urls_from_file(file_path):
    path = Path(file_path)
    suffix = path.suffix.lower()
    if suffix not in ('.csv', '.txt'):
        raise ValueError('Input file must be .csv or .txt')
    with path.open(encoding='utf-8-sig', newline='') as file:
        values = (row[0] for row in csv.reader(file) if row) if suffix == '.csv' else file
        return [value for raw in values if (value := raw.strip()) and not value.startswith('#')]


def interactive_input():
    folder = input('Folder for downloads [downloads]: ').strip() or 'downloads'
    if input('Load URLs from CSV or TXT? [y/N]: ').strip().lower() in ('y', 'yes'):
        return folder, load_urls_from_file(input('Path to URL list: ').strip())
    urls = []
    while (url := input('URL (or done): ').strip()).lower() != 'done':
        if url:
            urls.append(url)
    return folder, urls


def main(argv=None):
    parser = argparse.ArgumentParser(description='Download media or save web pages as HTML.')
    parser.add_argument('urls', nargs='*', metavar='URL')
    parser.add_argument('-i', '--input', action='append', default=[], metavar='FILE',
                        help='Read URLs from a TXT or first-column CSV file (repeatable)')
    parser.add_argument('-o', '--output', metavar='DIR', help='Output directory (default: downloads)')
    parser.add_argument('--dry-run', action='store_true', help='Classify URLs without downloading')
    args = parser.parse_args(argv)
    try:
        if not (args.urls or args.input or args.output or args.dry_run) and sys.stdin.isatty():
            output, urls = interactive_input()
        else:
            output = args.output or 'downloads'
            urls = [*args.urls, *(url for path in args.input for url in load_urls_from_file(path))]
        if not urls:
            parser.error('provide at least one URL or a nonempty --input file')
        output_dir = Path(output).expanduser()
        if not args.dry_run:
            output_dir.mkdir(parents=True, exist_ok=True)
        seen = set()
        succeeded = failed = duplicates = 0
        for url in urls:
            if url in seen:
                duplicates += 1
                continue
            seen.add(url)
            try:
                if args.dry_run:
                    kind = detect_file_type(url)
                    if kind == 'unknown':
                        raise ValueError('Expected an HTTP or HTTPS URL')
                    print(f'{kind}: {url}')
                else:
                    download_file_with_check(url, output_dir)
                succeeded += 1
            except (requests.RequestException, DownloadError, subprocess.CalledProcessError,
                    ValueError, OSError, RuntimeError) as error:
                failed += 1
                print(f'Failed URL #{len(seen)}: {error}', file=sys.stderr)
        if args.dry_run:
            print(f'{succeeded} planned, {failed} invalid, {duplicates} duplicate skipped')
        else:
            print(f'{succeeded} succeeded, {failed} failed, {duplicates} duplicate skipped')
        return int(failed > 0)
    except (ValueError, OSError, EOFError) as error:
        print(f'Error: {error}', file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print('\nInterrupted.', file=sys.stderr)
        return 130


if __name__ == '__main__':
    sys.exit(main())
