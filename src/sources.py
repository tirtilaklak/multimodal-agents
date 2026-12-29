"""Read fixed, public DuplexWorld-Omni artifacts without a model or a token."""
from __future__ import annotations

import csv
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tarfile
import time
from urllib.request import Request, urlopen
from urllib.error import HTTPError

ROOT = Path(__file__).resolve().parents[1]
REPO = "https://huggingface.co/datasets/CentificResearchLab/duplex-world-omni"
PIN = "a406fc73bb1ec599430eed0d20b59eb8ec7ff705"
CACHE = ROOT / ".work"
META = CACHE / "meta.git"
MEMBERS = ("stages.json", "task.yaml", "track.jsonl", "transcript.jsonl")


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write_csv(path, rows):
    rows = list(rows)
    check(rows, f"No rows for {path}")
    path.parent.mkdir(exist_ok=True, parents=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def request(relative, limit, extent=None):
    req = Request(f"{REPO}/resolve/{PIN}/{relative}")
    if extent:
        start, size = extent
        req.add_header("Range", f"bytes={start}-{start+limit-1}")
    for attempt in range(4):
        try:
            with urlopen(req, timeout=60) as response:
                if extent:
                    check(response.status == 206 and
                          response.getheader("Content-Range") == f"bytes {start}-{start+limit-1}/{size}",
                          f"Invalid range for {relative}")
                raw = response.read(limit + 1)
                check(len(raw) <= limit and (not extent or len(raw) == limit), relative)
                return raw
        except OSError as e:
            if attempt == 3 or (isinstance(e, HTTPError) and e.code not in (429, 500, 502, 503, 504)):
                raise
            time.sleep(2 ** (attempt + 1))


def git(*args, data=b"", lazy=False):
    env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
           "GIT_LFS_SKIP_SMUDGE": "1", "GIT_TERMINAL_PROMPT": "0",
           "GIT_NO_LAZY_FETCH": "0" if lazy else "1"}
    return subprocess.check_output(
        ["git", f"--git-dir={META}", "-c", "credential.helper=", "-c", "gc.auto=0", *args],
        input=data, env=env)


def fetch_meta():
    if not META.is_dir():
        CACHE.mkdir(exist_ok=True)
        git("init", "--bare", "--quiet")
        git("fetch", "--no-tags", "--depth=1", "--filter=blob:limit=8192", REPO, PIN)
    check(git("rev-parse", "--verify", PIN + "^{commit}").decode().strip() == PIN, "Wrong revision")


def objects(paths, lazy=False):
    """Git paths come from validated IDs, never from a network redirect."""
    data = "".join(f"{PIN}:{p}\n" for p in paths).encode()
    stream = io.BytesIO(git("cat-file", "--batch", data=data, lazy=lazy))
    result = {}
    for path in paths:
        header = stream.readline().split()
        check(len(header) == 3 and header[1] == b"blob", f"Missing Git object for {path}")
        raw = stream.read(int(header[2]))
        check(stream.read(1) == b"\n", f"Short Git object for {path}")
        result[path] = raw
    return result


def table_files(folder, fetch):
    paths = {}
    with (ROOT / "data" / "tables.csv").open(encoding="utf-8") as f:
        entries = list(csv.DictReader(f))
    for row in entries:
        name, size = row["filename"], int(row["bytes"])
        path = folder / name
        if fetch and not path.exists():
            folder.mkdir(parents=True, exist_ok=True)
            raw = request("data/" + name, size)
            check(sha(raw) == row["sha256"], f"Unexpected data for {name}")
            path.write_bytes(raw)
        check(path.stat().st_size == size and sha(path.read_bytes()) == row["sha256"], name)
        paths[path.stem] = path
    return paths


def members_from_tail(raw, entries, offset, names=MEMBERS):
    """Read only named regular files. No extraction of archive paths to disk."""
    members = {}
    for name in names:
        path = f"record/{name}"
        entry = next(e for e in entries if e["path"] == path)
        pos = raw.find(path.encode() + b"\0")
        check(pos >= 0 and (pos + offset) % 512 == 0, f"Missing header {name}")
        info = tarfile.TarInfo.frombuf(raw[pos:pos+512], "utf-8", "strict")
        check(info.name == path and info.isreg() and info.size == entry["bytes"], path)
        content = raw[pos+512:pos+512+info.size]
        check(sha(content) == entry["sha256"], f"Hash mismatch for {path}")
        members[name] = content
    return members


def archive_inputs(folders, fetch=False):
    paths = [f"{d}/{n}" for d in folders for n in ("manifest.json", "record.tar")]
    # Git stores only the LFS pointer for record.tar. The small manifests load
    # on demand, and only when the caller has authorized network access.
    return objects(paths, lazy=fetch)


def load_tail(folder, inputs, fetch=False):
    manifest = inputs[f"{folder}/manifest.json"]
    entries = [e for e in json.loads(manifest)["files"] if e["stored"] == "record.tar"]
    i = next(i for i, e in enumerate(entries) if e["path"] == "record/stages.json")
    # Allow for PAX headers, 512-byte file padding and the terminal tar blocks.
    length = sum(e["bytes"] + 2048 for e in entries[i:]) + 16384
    path = f"{folder}/record.tar"
    pointer = inputs[path].decode().splitlines()
    check(pointer[0] == "version https://git-lfs.github.com/spec/v1", "Missing LFS pointer")
    size = int(pointer[-1].removeprefix("size "))
    check(0 < length < min(size, 5_000_000), "Unexpected archive size")
    cache = CACHE / "tails" / (folder.replace("/", "_") + ".gz")
    if cache.is_file():
        raw = gzip.decompress(cache.read_bytes())
    elif fetch:
        raw = request(path, length, (size - length, size))
    else:
        raise FileNotFoundError(f"Run with --fetch to obtain {path}")
    check(len(raw) == length, f"Invalid archive tail {path}")
    members = members_from_tail(raw, entries, size - length)
    if not cache.exists():
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_bytes(gzip.compress(raw, compresslevel=2, mtime=0))
    return members, dict(manifest_sha256=sha(manifest), offset=size-length, length=length,
                         **{name.split('.')[0]+'_sha256': sha(v) for name, v in members.items()})


def side_record(folder, inputs, name, fetch=False):
    """Read an individually hashed event or outcome log without extracting a tar."""
    entries = [e for e in json.loads(inputs[folder+"/manifest.json"])["files"]
               if e["stored"] == "record.tar"]
    index = next(i for i, e in enumerate(entries) if e["path"] == "record/" + name)
    entry = entries[index]
    cache = CACHE / "logs" / (folder.replace("/", "_") + "_" + name + ".gz")
    if cache.is_file():
        content = gzip.decompress(cache.read_bytes())
    elif fetch:
        path = folder + "/record.tar"
        size = int(inputs[path].decode().splitlines()[-1].removeprefix("size "))
        if name == "events.jsonl":
            start = 0
            length = sum(e["bytes"] + 2048 for e in entries[:index+1])
        elif name == "outcome.json":
            start = size - sum(e["bytes"] + 2048 for e in entries[index:]) - 16384
            length = entry["bytes"] + len(entries[index:]) * 2048 + 16384
        else:
            raise ValueError(name)
        check(0 <= start < size and length <= 1_000_000, name)
        raw = request(path, length, (start, size))
        content = members_from_tail(raw, entries, start, (name,))[name]
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_bytes(gzip.compress(content, compresslevel=2, mtime=0))
    else:
        raise FileNotFoundError(f"Run with --fetch for {folder}/{name}")
    check(sha(content) == entry["sha256"], f"Corrupt {name}")
    return content
