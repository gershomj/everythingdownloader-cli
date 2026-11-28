import subprocess
import sys
import tempfile
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from unittest.mock import patch

SCRIPT = Path(__file__).with_name('everythingdownloader.py')


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != '/ok':
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.end_headers()
        self.wfile.write(b'<title>Local test</title><p>Saved</p>')

    def log_message(self, *args):
        pass


class BatchTests(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), *args], input='',
                              capture_output=True, text=True, timeout=10)

    def test_help_runs_without_interactive_input(self):
        result = self.run_cli('--help')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('--input', result.stdout)

    def test_dry_run_classifies_and_skips_duplicate_without_creating_output(self):
        url = 'https://www.youtube.com/playlist?list=example'
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'links.TXT'
            path.write_text(f'# a note\n\n{url}\n', encoding='utf-8-sig')
            out = Path(tmp) / 'not-created'
            result = self.run_cli('--input', str(path), '-o', str(out), '--dry-run', url)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.count(url), 1)
            self.assertIn('youtube_playlist', result.stdout)
            self.assertFalse(out.exists())

    def test_batch_continues_after_a_failed_download_and_exits_nonzero(self):
        with ThreadingHTTPServer(('127.0.0.1', 0), Handler) as server, tempfile.TemporaryDirectory() as tmp:
            worker = Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                base = f'http://127.0.0.1:{server.server_port}'
                result = self.run_cli('-o', tmp, base + '/missing', base + '/ok', base + '/ok')
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertIn('1 succeeded, 1 failed, 1 duplicate skipped', result.stdout)
                self.assertIn('404', result.stderr)
                self.assertIn('Saved', (Path(tmp) / 'Local test.html').read_text())
            finally:
                server.shutdown()
                worker.join()

    def test_playlist_uses_media_backend(self):
        import everythingdownloader as app
        url = 'https://www.youtube.com/playlist?list=example'
        with patch.object(app, 'download_video') as download:
            app.download_file_with_check(url, '.')
            download.assert_called_once_with(url, '.')

    def test_non_provider_host_stays_a_website(self):
        import everythingdownloader as app
        self.assertEqual(app.detect_file_type('https://example.com/?next=youtu.be'), 'website')


if __name__ == '__main__':
    unittest.main()
