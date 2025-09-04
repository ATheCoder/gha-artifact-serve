import os, sys, re, zipfile, http.server, socketserver, shutil, threading, tempfile, functools
from concurrent.futures import ThreadPoolExecutor, as_completed
import requests
from tqdm import tqdm
import argparse

def parse_artifact_url(url):
    url = url.lstrip('@')
    m = re.match(r'https://github\.com/([^/]+)/([^/]+)/actions/runs/(\d+)/artifacts/(\d+)', url)
    if not m: raise ValueError(f"Invalid artifact URL: {url}")
    return m.groups()

def get_file_size(url, headers):
    r = requests.head(url, headers=headers, timeout=30)
    r.raise_for_status()
    return int(r.headers.get('content-length', 0))

def download_chunk(url, headers, start, end, chunk_data, idx, pbar):
    h = dict(headers); h['Range'] = f'bytes={start}-{end}'
    with requests.get(url, headers=h, stream=True, timeout=60) as r:
        r.raise_for_status()
        buf = bytearray()
        for chunk in r.iter_content(chunk_size=8192):
            if chunk: buf.extend(chunk); pbar.update(len(chunk))
    chunk_data[idx] = bytes(buf)

def download_single(zip_url, headers, out_file):
    with requests.get(zip_url, headers=headers, stream=True, timeout=60) as r:
        r.raise_for_status()
        total = int(r.headers.get('content-length', 0))
        with open(out_file, "wb") as f, tqdm(total=total, unit='B', unit_scale=True, desc="Downloading") as pbar:
            for chunk in r.iter_content(chunk_size=8192):
                if chunk: f.write(chunk); pbar.update(len(chunk))

def download_concurrent(zip_url, headers, out_file, n):
    try:
        total = get_file_size(zip_url, headers)
        if total == 0: return download_single(zip_url, headers, out_file)
    except: return download_single(zip_url, headers, out_file)
    size = total // n
    if size == 0: return download_single(zip_url, headers, out_file)
    chunks, data = [], {}
    for i in range(n):
        s = i*size; e = (s+size-1) if i<n-1 else (total-1)
        chunks.append((s,e,i))
    with tqdm(total=total, unit='B', unit_scale=True, desc="Downloading") as pbar:
        with ThreadPoolExecutor(max_workers=n) as ex:
            futs = [ex.submit(download_chunk, zip_url, headers, s, e, data, i, pbar) for s,e,i in chunks]
            for fut in as_completed(futs): fut.result()
    with open(out_file,'wb') as f:
        for i in range(n):
            if i not in data: raise RuntimeError(f"Missing chunk {i}")
            f.write(data[i])

def serve(dirpath, port):
    Handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=dirpath)
    with socketserver.TCPServer(('', port), Handler) as httpd:
        print(f"Serving {dirpath} on http://127.0.0.1:{port}")
        httpd.serve_forever()

def main():
    p = argparse.ArgumentParser(prog="gha-artifact-serve")
    p.add_argument("artifact_url")
    p.add_argument("-c","--connections", type=int, default=4)
    p.add_argument("-o","--out", default="artifact.zip")
    p.add_argument("-d","--dir", default="playwright-report")
    p.add_argument("-p","--port", type=int, default=9092)
    p.add_argument("--no-serve", action="store_true")
    p.add_argument("--keep-zip", action="store_true")
    a = p.parse_args()

    token = os.getenv("GITHUB_TOKEN")
    if not token: print("Error: GITHUB_TOKEN not set.", file=sys.stderr); sys.exit(1)

    owner, repo, run_id, artifact_id = parse_artifact_url(a.artifact_url)
    zip_url = f"https://api.github.com/repos/{owner}/{repo}/actions/artifacts/{artifact_id}/zip"
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json", "User-Agent": "gha-artifact-serve"}

    if a.no_serve:
        if os.path.exists(a.dir): shutil.rmtree(a.dir)
        if os.path.exists(a.out): os.remove(a.out)
        print(f"Downloading artifact {artifact_id} from {owner}/{repo}...")
        try:
            download_concurrent(zip_url, headers, a.out, max(1, a.connections))
        except Exception as e:
            print(f"Concurrent failed: {e}; falling back to single.")
            download_single(zip_url, headers, a.out)
        with zipfile.ZipFile(a.out,'r') as z: z.extractall(a.dir)
        if not a.keep_zip: os.remove(a.out)
        print(f"Extracted to {a.dir}")
        return

    with tempfile.TemporaryDirectory(prefix="gha-artifact-serve-") as tmpdir:
        zip_path = os.path.join(tmpdir, os.path.basename(a.out))
        extract_dir = os.path.join(tmpdir, os.path.basename(a.dir))

        print(f"Downloading artifact {artifact_id} from {owner}/{repo}...")
        try:
            download_concurrent(zip_url, headers, zip_path, max(1, a.connections))
        except Exception as e:
            print(f"Concurrent failed: {e}; falling back to single.")
            download_single(zip_url, headers, zip_path)

        with zipfile.ZipFile(zip_path,'r') as z: z.extractall(extract_dir)

        if a.keep_zip:
            try:
                shutil.copy2(zip_path, a.out)
                print(f"Saved zip to {a.out}")
            except Exception as e:
                print(f"Warning: failed to save zip to {a.out}: {e}", file=sys.stderr)

        try:
            serve(extract_dir, a.port)
        except KeyboardInterrupt:
            pass