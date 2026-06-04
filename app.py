from flask import Flask, render_template, request, jsonify, send_from_directory
import yt_dlp
import os
import threading
import uuid
import shutil
from datetime import datetime

app = Flask(__name__)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DOWNLOAD_DIR = os.path.join(BASE_DIR, 'downloads')
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

downloads = {}


def has_ffmpeg():
    return shutil.which('ffmpeg') is not None


def get_format(quality):
    h = quality.replace('p', '')
    if has_ffmpeg():
        return (
            f'bestvideo[height<={h}][ext=mp4]+bestaudio[ext=m4a]'
            f'/bestvideo[height<={h}]+bestaudio'
            f'/best[height<={h}]'
            f'/best'
        )
    # Without ffmpeg: prefer combined streams
    return f'best[height<={h}][ext=mp4]/best[height<={h}]/best'


def human_size(n):
    for unit in ['B', 'KB', 'MB', 'GB']:
        if n < 1024:
            return f'{n:.1f} {unit}'
        n /= 1024
    return f'{n:.1f} TB'


def do_download(dl_id, url, quality):
    d = downloads[dl_id]

    def hook(info):
        if info['status'] == 'downloading':
            raw = info.get('_percent_str', '0').strip().replace('%', '')
            try:
                d['progress'] = float(raw)
            except ValueError:
                pass
            if not d['title']:
                d['title'] = info.get('info_dict', {}).get('title', '')
            d['speed'] = info.get('_speed_str', '').strip()
            d['eta'] = info.get('_eta_str', '').strip()
            d['status'] = 'downloading'
        elif info['status'] == 'finished':
            d['status'] = 'merging'
            d['progress'] = 99

    opts = {
        'format': get_format(quality),
        'outtmpl': os.path.join(DOWNLOAD_DIR, '%(title)s.%(ext)s'),
        'progress_hooks': [hook],
        'quiet': True,
        'no_warnings': True,
    }
    if has_ffmpeg():
        opts['merge_output_format'] = 'mp4'

    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=True)
            d.update({
                'status': 'done',
                'progress': 100,
                'title': info.get('title', d['title'] or 'Vidéo'),
                'thumbnail': info.get('thumbnail', ''),
            })
    except Exception as e:
        d.update({'status': 'error', 'error': str(e)})


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/api/ffmpeg')
def check_ffmpeg():
    return jsonify({'available': has_ffmpeg()})


@app.route('/api/download', methods=['POST'])
def start_download():
    body = request.get_json() or {}
    url = body.get('url', '').strip()
    quality = body.get('quality', '720p')

    if not url:
        return jsonify({'error': 'URL manquante'}), 400

    dl_id = uuid.uuid4().hex[:8]
    downloads[dl_id] = {
        'id': dl_id, 'url': url, 'quality': quality,
        'status': 'starting', 'progress': 0,
        'title': '', 'error': None, 'speed': '', 'eta': '',
        'thumbnail': '',
    }
    threading.Thread(target=do_download, args=(dl_id, url, quality), daemon=True).start()
    return jsonify({'id': dl_id})


@app.route('/api/progress/<dl_id>')
def get_progress(dl_id):
    d = downloads.get(dl_id)
    if not d:
        return jsonify({'error': 'Not found'}), 404
    return jsonify(d)


@app.route('/api/files')
def list_files():
    result = []
    valid_exts = {'.mp4', '.mkv', '.webm', '.avi', '.mov'}
    for name in os.listdir(DOWNLOAD_DIR):
        if os.path.splitext(name)[1].lower() in valid_exts:
            p = os.path.join(DOWNLOAD_DIR, name)
            result.append({
                'name': name,
                'size': human_size(os.path.getsize(p)),
                'date': datetime.fromtimestamp(os.path.getmtime(p)).strftime('%d/%m/%Y %H:%M'),
            })
    result.sort(key=lambda x: x['date'], reverse=True)
    return jsonify(result)


@app.route('/api/file/<path:name>')
def get_file(name):
    return send_from_directory(DOWNLOAD_DIR, name, as_attachment=True)


@app.route('/api/delete/<path:name>', methods=['DELETE'])
def delete_file(name):
    path = os.path.join(DOWNLOAD_DIR, name)
    if os.path.exists(path) and os.path.abspath(path).startswith(DOWNLOAD_DIR):
        os.remove(path)
        return jsonify({'ok': True})
    return jsonify({'error': 'Fichier introuvable'}), 404


@app.route('/api/folder')
def open_folder():
    os.startfile(DOWNLOAD_DIR)
    return jsonify({'ok': True})


if __name__ == '__main__':
    print()
    print('  ╔══════════════════════════════════════╗')
    print('  ║         YT Downloader  v1.0          ║')
    print('  ╚══════════════════════════════════════╝')
    print()
    print(f'  Dossier  : {DOWNLOAD_DIR}')
    ffmpeg_status = "OK - haute qualite disponible" if has_ffmpeg() else "NON TROUVE - qualite limitee (voir README)"
    print(f'  FFmpeg   : {ffmpeg_status}')
    print(f'  Adresse  : http://localhost:5000')
    print()
    app.run(host='0.0.0.0', port=5000, debug=False)
