"""Parallel HTTP Range download of ONE public file with a published size and SHA-256 (no credentials). Resumable: finished chunks are recorded in
<dst>.chunks and skipped on a rerun. The final file is only renamed into place after its size and SHA-256 match.

    python -I download_ranged.py URL DST SIZE SHA256 [--workers 8]
"""
import argparse, hashlib, json, os, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
import requests

CHUNK = 32 * 1024 * 1024
UA = "sanketika-data/1.0"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("url"); ap.add_argument("dst"); ap.add_argument("size", type=int); ap.add_argument("sha256"); ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args(argv)
    part, log = a.dst + ".part", a.dst + ".chunks"
    done = set(json.load(open(log))) if os.path.exists(log) else set()
    n = (a.size + CHUNK - 1) // CHUNK
    if not os.path.exists(part):
        with open(part, "wb") as f:
            f.truncate(a.size)
    lock = threading.Lock(); t0 = time.time(); got = [0]
    fd = os.open(part, os.O_RDWR | getattr(os, "O_BINARY", 0))
    tl = threading.local()

    def one(i):
        s = getattr(tl, "s", None) or requests.Session(); tl.s = s
        a0 = i * CHUNK; b0 = min(a.size, a0 + CHUNK) - 1
        for att in range(10):
            try:
                r = s.get(a.url, headers={"Range": "bytes=%d-%d" % (a0, b0), "User-Agent": UA}, timeout=(20, 90))   # the redirect is followed afresh each time
                if r.status_code != 206 or len(r.content) != b0 - a0 + 1:
                    raise IOError("HTTP %d len %d" % (r.status_code, len(r.content)))
                with lock:
                    os.lseek(fd, a0, 0); os.write(fd, r.content); done.add(i); got[0] += len(r.content)
                    json.dump(sorted(done), open(log, "w"))
                    if len(done) % 10 == 0 or len(done) == n:
                        el = time.time() - t0
                        print("progress %d/%d chunks, %.2f MB/s" % (len(done), n, got[0] / 1e6 / max(el, 1e-6)), flush=True)
                return
            except Exception as e:  # noqa: BLE001
                time.sleep(min(60, 2 ** att))
        raise IOError("chunk %d failed" % i)

    try:
        with ThreadPoolExecutor(a.workers) as ex:
            list(ex.map(one, [i for i in range(n) if i not in done]))
    finally:
        os.close(fd)
    h = hashlib.sha256()
    with open(part, "rb") as f:
        for b in iter(lambda: f.read(16 << 20), b""):
            h.update(b)
    ok = os.path.getsize(part) == a.size and h.hexdigest() == a.sha256
    print("FINAL", "VERIFIED" if ok else "HASH_MISMATCH", h.hexdigest(), "elapsed_s", round(time.time() - t0), flush=True)
    if ok:
        os.replace(part, a.dst); os.remove(log)
    return 0 if ok else 3


if __name__ == "__main__":
    sys.exit(main())
