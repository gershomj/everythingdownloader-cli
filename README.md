# Everything Downloader CLI

Save web pages as HTML, download YouTube videos and playlists with yt-dlp,
or pass Spotify track and playlist links to spotDL. Use it only for content
you have permission to download. HTML snapshots do not include linked assets.

## Setup

Use Python 3.10 or newer and install FFmpeg on your PATH for media processing.

```sh
python -m pip install -r requirements.txt
```

## Usage

```sh
python everythingdownloader.py --help
python everythingdownloader.py -o downloads 'https://example.com/'
python everythingdownloader.py -i links.txt -i links.csv -o downloads
python everythingdownloader.py --dry-run -i links.txt
```

Run without arguments in a terminal for interactive prompts. TXT files take
one URL per line; CSV files use the first column and have no header. Blank
lines and lines starting with `#` are ignored. Duplicate URLs are skipped
within each run. Dry run makes no downloads and creates no output directory.

The batch continues after individual failures and prints a summary. Exit
codes: `0` success, `1` a download or input error, `2` invalid CLI usage,
`130` interrupted with Ctrl+C.

Run the offline tests with:

```sh
python -m unittest -v
```
