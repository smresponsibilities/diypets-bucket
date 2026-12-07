"""Generate a Scoop update using published GitHub release metadata and bytes."""
import argparse
import hashlib
import json
import re
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

REPO = "smresponsibilities/diypets"
NAME = "diypets-x86_64-pc-windows-msvc.zip"
BINS = {"diypets.exe", "diypets-settings.exe", "diypets-creator.exe"}


def stable(value):
    if not re.fullmatch(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)", value):
        raise ValueError("Invalid stable version")
    return tuple(map(int, value.split(".")))


def get(url, limit):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "DIYPets-Scoop-verifier"}), timeout=90) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Download exceeds bound")
    return data


def verify(release, old, out):
    version = release["tag_name"].removeprefix("v")
    if release["tag_name"] != "v" + version or release["draft"] or release["prerelease"] or not release["published_at"]:
        raise ValueError("Not a published stable release")
    if stable(version) < stable(old["version"]):
        raise ValueError("Refusing version rollback")
    base = f"https://github.com/{REPO}/releases/download/v{version}/"
    assets = {a["name"]: a for a in release["assets"]}
    if len(assets) != len(release["assets"]):
        raise ValueError("Duplicate asset names")
    for name in (NAME, NAME + ".sha256"):
        a = assets[name]
        if a["browser_download_url"] != base + name:
            raise ValueError("Unexpected release URL")
    data = get(base + NAME, 256 * 1024 * 1024)
    sha = hashlib.sha256(data).hexdigest()
    checksum = get(base + NAME + ".sha256", 4096).decode("ascii").split()
    if (len(checksum) != 2 or checksum[0].lower() != sha or checksum[1].lstrip("*") != NAME
            or assets[NAME]["size"] != len(data) or assets[NAME].get("digest") != "sha256:" + sha):
        raise ValueError("Archive integrity mismatch")
    out.mkdir(parents=True, exist_ok=False)
    archive = out / NAME
    archive.write_bytes(data)
    with zipfile.ZipFile(archive) as z:
        names = set()
        size = 0
        for item in z.infolist():
            p = PurePosixPath(item.filename)
            key = str(p).lower()
            if p.is_absolute() or ".." in p.parts or "\\" in item.filename or ":" in item.filename or key in names or (item.external_attr >> 16) & 0o170000 == 0o120000:
                raise ValueError("Unsafe archive member")
            size += item.file_size
            if size > 1024 * 1024 * 1024:
                raise ValueError("Expanded archive too large")
            names.add(key)
        required = BINS | {"catalog.json"} | {f"assets/{p}/deskpet.xml" for p in ("dog", "polar_bear", "goat", "stegosaurus", "highland_cow")}
        if not required <= names or z.testzip() is not None:
            raise ValueError("Missing or corrupt archive members")
    if set(old["bin"]) != BINS:
        raise ValueError("Unexpected Scoop executable aliases")
    prior = old["architecture"]["64bit"]
    if old["version"] == version and (prior["hash"] != sha or prior["url"] != base + NAME):
        raise ValueError("Published version mutated")
    old["version"] = version
    prior.update(url=base + NAME, hash=sha)
    (out / "diypets.json").write_text(json.dumps(old, indent=4) + "\n", encoding="utf-8")
    print(f"Verified {version} {sha}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--version", default="")
    p.add_argument("--out", type=Path, default=Path("candidate"))
    a = p.parse_args()
    if a.version:
        stable(a.version)
    path = "tags/v" + a.version if a.version else "latest"
    release = json.loads(get(f"https://api.github.com/repos/{REPO}/releases/{path}", 4 * 1024 * 1024))
    verify(release, json.loads(Path("bucket/diypets.json").read_text()), a.out)
