"""Download ad creative images so they still show after the platform's signed links expire."""
from __future__ import annotations

import base64
import mimetypes
import urllib.request
from pathlib import Path

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
EXT = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp", "image/gif": ".gif"}
MAX_BYTES = 6 * 1024 * 1024


def _fetch(url: str) -> tuple[bytes, str] | None:
    if not url or not url.startswith(("http://", "https://")):
        return None
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "image/*,*/*;q=0.5"})
        with urllib.request.urlopen(req, timeout=25) as r:
            ctype = (r.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            data = r.read(MAX_BYTES + 1)
    except Exception:
        return None
    if len(data) > MAX_BYTES or len(data) < 500:
        return None
    if ctype not in EXT:  # some CDNs send octet-stream; sniff the bytes
        if data[:3] == b"\xff\xd8\xff":
            ctype = "image/jpeg"
        elif data[:8] == b"\x89PNG\r\n\x1a\n":
            ctype = "image/png"
        elif data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            ctype = "image/webp"
        elif data[:3] == b"GIF":
            ctype = "image/gif"
        else:
            return None
    return data, ctype


def save_ad_images(run_dir: Path, comp: dict, log=None) -> int:
    """Fetch each ad's image_url into runs/<id>/media and set ad['image_local']. Returns images saved."""
    ads = ((comp.get("adlib") or comp.get("presence") or {}).get("ads")) or []
    media = run_dir / "media"
    saved = 0
    for i, ad in enumerate(ads):
        if ad.get("image_local"):
            continue
        got = _fetch(ad.get("image_url") or "")
        if not got:
            continue
        data, ctype = got
        media.mkdir(exist_ok=True)
        name = f"{comp['id']}-{i + 1}{EXT[ctype]}"
        (media / name).write_bytes(data)
        ad["image_local"] = f"media/{name}"
        saved += 1
    if log:
        with_url = sum(1 for a in ads if a.get("image_url"))
        log(f"{comp['name']}: saved {saved} ad images ({with_url} of {len(ads)} ads had an image link)")
    return saved


def inline_images(data: dict, run_dir: Path) -> None:
    """For the standalone HTML export: turn local image paths into data: URIs."""
    for comp in data.get("competitors") or []:
        for ad in ((comp.get("adlib") or comp.get("presence") or {}).get("ads")) or []:
            rel = ad.get("image_local")
            if not rel:
                continue
            f = run_dir / rel
            if f.is_file():
                ctype = mimetypes.guess_type(f.name)[0] or "image/jpeg"
                ad["image_local"] = f"data:{ctype};base64," + base64.b64encode(f.read_bytes()).decode()
