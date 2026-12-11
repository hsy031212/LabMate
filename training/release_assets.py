"""Download and verify the versioned LabMate training archives."""

import hashlib
import json
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory
from urllib.request import urlopen
from zipfile import ZipFile


MANIFEST = Path(__file__).with_name("release_assets.json")


def checksum(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def fetch(name, directory):
    release = json.loads(MANIFEST.read_text(encoding="utf-8"))
    entry = release["assets"][name]
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / name
    if target.is_file() and checksum(target) == entry["sha256"]:
        return target
    with NamedTemporaryFile(prefix=f".{target.name}.", dir=directory, delete=False) as temporary:
        download = Path(temporary.name)
    try:
        with urlopen(f"{release['download_base']}/{name}", timeout=90) as source, download.open("wb") as sink:
            for block in iter(lambda: source.read(1024 * 1024), b""):
                sink.write(block)
        if download.stat().st_size != entry["bytes"] or checksum(download) != entry["sha256"]:
            raise ValueError(f"다운로드 파일 SHA-256 또는 크기 불일치: {name}")
        download.replace(target)
    finally:
        download.unlink(missing_ok=True)
    return target


def unpack(archive, output):
    if output.is_dir():
        return output
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".asset-", dir=output.parent) as temporary:
        staging = Path(temporary) / "content"
        staging.mkdir()
        with ZipFile(archive) as bundle:
            for name in bundle.namelist():
                if not (staging / name).resolve().is_relative_to(staging.resolve()):
                    raise ValueError(f"ZIP의 잘못된 경로: {name}")
            bundle.extractall(staging)
        staging.rename(output)
    return output
