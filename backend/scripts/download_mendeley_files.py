"""Download every file of one public Mendeley Data dataset version (no credentials), verifying each file's size and SHA-256 from Mendeley's own listing.

    python -I download_mendeley_files.py DATASET_ID VERSION DEST_DIR [--workers 4]

File names come from the listing, so they are checked: no path separators, no "..", no leading dot; anything else is refused, never written.
"""
import argparse, concurrent.futures as cf, hashlib, json, os, re, sys, time
import requests

UA = "sanketika-data/1.0"
SAFE = re.compile(r"^[A-Za-z0-9 _\-\.\(\)&,']{1,200}$")


def fetch(f, dest):
    name = f["filename"]
    if not SAFE.match(name) or ".." in name or name.startswith("."):
        return name, "REFUSED_UNSAFE_NAME"
    cd = f.get("content_details") or {}
    size, sha, url = int(cd.get("size") or f.get("size")), cd.get("sha256_hash"), cd.get("download_url")
    dst = os.path.join(dest, name)
    if os.path.exists(dst) and os.path.getsize(dst) == size:
        h = hashlib.sha256(open(dst, "rb").read()).hexdigest()
        if h == sha:
            return name, "ALREADY_OK"
    for att in range(6):
        try:
            r = requests.get(url, headers={"User-Agent": UA}, timeout=(20, 120))
            r.raise_for_status()
            data = r.content
            if len(data) == size and hashlib.sha256(data).hexdigest() == sha:
                with open(dst + ".part", "wb") as o:
                    o.write(data)
                os.replace(dst + ".part", dst)
                return name, "OK"
            last = "size/hash mismatch"
        except Exception as e:  # noqa: BLE001
            last = type(e).__name__
        time.sleep(2 ** att)
    return name, "FAILED " + last


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("dataset"); ap.add_argument("version"); ap.add_argument("dest"); ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args(argv)
    os.makedirs(a.dest, exist_ok=True)
    files = requests.get("https://data.mendeley.com/public-api/datasets/%s/files" % a.dataset, params={"folder_id": "root", "version": a.version},
                         headers={"User-Agent": UA}, timeout=60).json()
    json.dump(files, open(os.path.join(a.dest, "_mendeley_listing.json"), "w"), indent=1)
    t0 = time.time(); res = {}
    with cf.ThreadPoolExecutor(a.workers) as ex:
        for k, (name, st) in enumerate(ex.map(lambda f: fetch(f, a.dest), files), 1):
            res[name] = st
            if k % 20 == 0:
                print("progress", k, "of", len(files), round(time.time() - t0), "s", flush=True)
    bad = {n: s for n, s in res.items() if s not in ("OK", "ALREADY_OK")}
    print("FINAL", "ALL_VERIFIED" if not bad else "INCOMPLETE", len(res) - len(bad), "of", len(res), "verified", bad, "elapsed_s", round(time.time() - t0), flush=True)
    return 0 if not bad else 3


if __name__ == "__main__":
    sys.exit(main())
