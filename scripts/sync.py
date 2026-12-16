#!/usr/bin/env python3
import json
import re
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit, urlunsplit
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
FX = "https://api.fxtwitter.com/status/"
MAX_PREVIEW_BYTES = 60_000
ID_RE = re.compile(r"^[a-z0-9-]{1,64}$")
POST_PATH = re.compile(r"/([A-Za-z0-9_]{1,15})/status/([0-9]+)(?:/.*)?")
EAST_ASIAN = re.compile(r"[\u3040-\u30ff\u3400-\u9fff]")
PROMPT_HEADER = re.compile(
    r"(?im)^[ \t]*(?:\*\*)?(?:(?:here(?:'s|’s| is) the |video |full )?prompts?(?:[ \t]+(?:below|here))?|提示[词詞]|プロンプト|프롬프트|---+[ \t]*prompt[ \t]*---+)"
    r"[ \t]*(?:\*\*)?(?:[!👇⬇↓️：:—–-]+[ \t]*(?:\*\*)?[ \t]*|$)"
)
VIDEO_TAG = re.compile(r"@Video[1-5]\b")
IMAGE_TAG = re.compile(r"@Image(?:1\d|20|[1-9])\b")
AUDIO_TAG = re.compile(r"@Audio[1-5]\b")
CONTINUE_RE = re.compile(
    r"(?i)(?:\bthe previous video\b|\bcontinue (?:it|the clip|this clip|the video|the previous video)\b|\bhard cut to\b)"
)
EDIT_RE = re.compile(
    r"(?i)(?:\b(?:restyle|edit|transform|turn)\s+@Video[1-5]\b|\b(?:replace|remove)\b.+\b@Video[1-5]\b)"
)
IMAGE_START = re.compile(r"(?i)\b(?:start(?:ing)?|first|opening) frame\b|首帧|ファーストフレーム")
WEB_LINK = re.compile(r"(?i)(?:https?://\S+|(?<![A-Za-z0-9_])www\.[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+)")
MODEL = "Meta Muse Video 2"
MODEL_MENTION = re.compile(r"(?i)\bmuse(?:\s+video)?\s*2(?:\.0)?(?![\d.])")
VALID_MODES = frozenset({"t2v", "i2v", "r2v", "v2v", "continue"})
CATEGORIES = {
    "music-videos": ("music-video", "singing"),
    "dance": ("dance-cover", "choreography"),
    "dialogue": ("dialogue-audio-drama", "dialogue-comedy"),
    "character-consistency": ("character-sheet", "multi-reference", "short-films", "animation"),
    "product-ads": ("commercial-product", "ads-fashion"),
    "restyle": ("video-to-video", "video-editing", "v2v"),
    "continue-video": ("video-extension", "continue", "extend"),
    "vertical-social": ("vertical-9-16", "social-clip", "ugc"),
    "more": ("benchmarks-comparisons",),
}
CATEGORY_BY_SOURCE = {
    source: category for category, keys in CATEGORIES.items() for source in (category, *keys)
}
LANGUAGES = {"zh": "zh-CN", "zh-cn": "zh-CN", "chinese": "zh-CN", "english": "en", "japanese": "ja", "korean": "ko"}
RATIOS = {(21, 9): "21:9", (16, 9): "16:9", (4, 3): "4:3", (1, 1): "1:1", (3, 4): "3:4", (9, 16): "9:16"}


@dataclass(frozen=True)
class Candidate:
    post_url: str
    creator: str
    title: str
    category: str
    prompt: str = ""
    mode: str = ""
    language: str = ""
    media_hint: str = ""


def request_bytes(url, limit=5_000_000, retries=3):
    request = Request(url, headers={"User-Agent": "awesome-muse-video-2-prompts/1.0"})
    for attempt in range(retries):
        try:
            with urlopen(request, timeout=25) as response:
                return response.read(limit)
        except HTTPError as error:
            if 400 <= error.code < 500 or attempt == retries - 1:
                raise
            time.sleep(0.5 * (attempt + 1))
        except OSError:
            if attempt == retries - 1:
                raise
            time.sleep(0.5 * (attempt + 1))


def read_json(url):
    return json.loads(request_bytes(url))


def post_address(url):
    parts = urlsplit(url)
    match = POST_PATH.fullmatch(parts.path)
    if parts.scheme == "https" and parts.hostname in {"x.com", "twitter.com", "www.x.com", "www.twitter.com"} and match:
        return match.groups()
    return None


def media_path(url):
    return urlsplit(url).path.rsplit(".", 1)[0]


def full_prompt(text):
    return text.strip() if isinstance(text, str) and len(text.strip()) >= 80 else ""


def prompt_has_web_link(text):
    return bool(isinstance(text, str) and WEB_LINK.search(text))


def prompt_from_caption(text):
    if not isinstance(text, str):
        return ""
    marker = PROMPT_HEADER.search(text)
    if not marker:
        opening = text.find("{")
        if opening < 0:
            return ""
        try:
            value, end = json.JSONDecoder().raw_decode(text[opening:])
        except ValueError:
            return ""
        return full_prompt(text[opening:opening + end]) if isinstance(value, dict) else ""
    extracted = re.sub(r"(?:\s+https://t\.co/\S+)+\s*$", "", text[marker.end():]).strip()
    if re.fullmatch(r"[^\n]+\n\s*Image:[^\n]+\n\s*Video:[^\n]+", extracted, re.I):
        return ""
    for open_q, close_q in (('"', '"'), ("“", "”")):
        if extracted.startswith(open_q):
            end_q = extracted.rfind(close_q)
            if end_q > 80:
                extracted = extracted[1:end_q].strip()
                break
    return full_prompt(extracted)


def read_feed(payload):
    rows = payload["entries"] if isinstance(payload, dict) else payload
    for row in rows:
        if row.get("promptSource", "original") != "original":
            continue
        yield Candidate(
            row["sourceUrl"],
            row["author"].removeprefix("@"),
            row["titleEn"],
            row["category"],
            prompt_from_caption(row["prompt"]),
            row.get("mode", ""),
            row.get("lang", ""),
            row.get("posterUrl") or "",
        )


SOURCES = ()


def discover(sources):
    candidates = []
    loaded = 0
    for url, read in sources:
        try:
            payload = read_json(url)
            if not isinstance(payload, (list, dict)):
                raise ValueError("expected a JSON list or object")
            found = list(read(payload))
        except (OSError, ValueError, KeyError, TypeError) as error:
            print(f"Source skipped {url}: {error}", flush=True)
            continue
        loaded += 1
        candidates.extend(found)
        size = len(payload.get("entries", [])) if isinstance(payload, dict) else len(payload)
        print(f"Source loaded {url}: {size} rows, {len(found)} candidates", flush=True)
    return loaded, candidates


def group_posts(candidates):
    posts = defaultdict(list)
    invalid = 0
    for candidate in candidates:
        address = post_address(candidate.post_url)
        if not address or address[0].lower() != candidate.creator.lower():
            invalid += 1
            continue
        posts[address[1]].append(candidate)
    return posts, invalid


def verify_post(post_id):
    try:
        result = read_json(FX + post_id)
    except HTTPError as error:
        if error.code in {404, 410}:
            return {"status": "missing post"}
        raise
    if result.get("code") in {404, 410}:
        return {"status": "missing post"}
    tweet = result["tweet"]
    if str(tweet["id"]) != post_id:
        raise ValueError(f"FxTwitter returned a different post for {post_id}")
    videos = []
    for video in (tweet.get("media") or {}).get("videos", []):
        thumbnail = urlsplit(video.get("thumbnail_url") or "")
        url = urlsplit(video.get("url") or "")
        if (thumbnail.scheme, thumbnail.hostname, url.scheme, url.hostname) != (
            "https", "pbs.twimg.com", "https", "video.twimg.com",
        ) or video.get("type") != "video":
            continue
        videos.append({
            "thumbnail": video["thumbnail_url"], "url": video["url"],
            "duration": video.get("duration"), "width": video.get("width"), "height": video.get("height"),
        })
    text = tweet.get("text") or ""
    return {
        "status": "found", "creator": tweet["author"]["screen_name"], "text": text,
        "videos": videos, "language": tweet.get("lang") or "und",
        "prompt": prompt_from_caption(text),
        "likes": tweet.get("likes") or 0,
    }


def download_preview(thumbnail):
    parts = urlsplit(thumbnail)
    path = media_path(thumbnail)
    for size in ("small", "360x360", "240x240"):
        url = urlunsplit((parts.scheme, parts.netloc, path, urlencode({"format": "jpg", "name": size}), ""))
        try:
            image = request_bytes(url, MAX_PREVIEW_BYTES)
        except HTTPError as error:
            if error.code != 404:
                raise
            continue
        if len(image) < MAX_PREVIEW_BYTES and image.startswith(b"\xff\xd8") and image.endswith(b"\xff\xd9"):
            return image
    return None


def prompt_language(prompt, declared, post_language):
    if declared:
        return LANGUAGES.get(declared.lower(), declared)
    east_asian = EAST_ASIAN.findall(prompt)
    if len(east_asian) >= sum(c.isascii() and c.isalpha() for c in prompt) / 3 and east_asian:
        return "ja" if re.search(r"[\u3040-\u30ff]", prompt) else "zh-CN"
    normalized = LANGUAGES.get(post_language.lower(), post_language)
    return normalized if normalized not in {"zh-CN", "ja", "und", "qme", "zxx"} else "en"


def video_ratio(video):
    width, height = video["width"], video["height"]
    if width and height:
        nearest = min(RATIOS, key=lambda ratio: abs(width / height - ratio[0] / ratio[1]))
        if abs(width / height - nearest[0] / nearest[1]) < 0.07:
            return RATIOS[nearest]
    return None


def prompt_mode(candidates, prompt):
    declared = next((entry.mode for entry in candidates if entry.mode in VALID_MODES), None)
    if declared:
        return declared
    rules = (
        ("continue", bool(CONTINUE_RE.search(prompt))),
        ("v2v", bool(VIDEO_TAG.search(prompt) or EDIT_RE.search(prompt))),
        ("r2v", bool(AUDIO_TAG.search(prompt) or IMAGE_TAG.search(prompt))),
        ("i2v", bool(IMAGE_START.search(prompt))),
    )
    for mode, matched in rules:
        if matched:
            return mode
    return "t2v"


def prompt_category(candidates):
    mapped = [CATEGORY_BY_SOURCE[entry.category] for entry in candidates if entry.category in CATEGORY_BY_SOURCE]
    for preferred in ("music-videos", "dance", "product-ads", "dialogue", "restyle", "continue-video"):
        if preferred in mapped:
            return preferred
    return mapped[0] if mapped else "more"


def choose_entry(post_id, candidates, verified, titles, added):
    if verified["status"] != "found":
        return verified["status"], None
    creator = verified["creator"]
    if not MODEL_MENTION.search(verified["text"]):
        return "not Muse Video 2", None
    matched = [entry for entry in candidates if entry.creator.lower() == creator.lower()]
    if not matched:
        return "author mismatch", None
    videos = verified["videos"]
    if not videos:
        return "no creator video and thumbnail", None
    selected = next((entry for entry in matched if entry.prompt), None)
    prompt = verified.get("prompt") or ""
    if not prompt or (selected and " ".join(prompt.split()) != " ".join(selected.prompt.split())):
        return "no matching full prompt", None
    if prompt_has_web_link(prompt):
        return "prompt contains web link", None
    mode = prompt_mode(matched, prompt)
    limit = 9_964 if mode == "i2v" else 10_000
    if len(prompt) > limit:
        return "prompt exceeds model character limit", None
    title = titles.get(post_id) or next(
        (entry.title for entry in matched if entry.title and not EAST_ASIAN.search(entry.title)), ""
    )
    if not title:
        return "no English title", None
    if selected and selected.media_hint:
        video = next((v for v in videos if media_path(v["thumbnail"]) == media_path(selected.media_hint)), None)
        if video is None:
            return "prompt and creator video differ", None
    elif len(videos) == 1:
        video = videos[0]
    else:
        return "ambiguous creator video", None

    return "ready", {
        "id": f"x-{post_id}", "title": title, "model": MODEL,
        "category": prompt_category(matched),
        "mode": mode,
        "duration": video["duration"], "aspect_ratio": video_ratio(video),
        "language": prompt_language(prompt, selected.language if selected else "", verified["language"]),
        "prompt": prompt, "creator": creator, "post_url": f"https://x.com/{creator}/status/{post_id}",
        "thumbnail": video["thumbnail"], "video_url": video["url"], "date_added": added,
        "likes": verified["likes"],
    }


def read_local(path, empty):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else empty


def write_if_changed(path, content):
    if path.exists() and path.read_bytes() == content:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as staged:
        temp = Path(staged.name)
        try:
            staged.write(content)
            staged.close()
            temp.chmod(0o644)
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def sync(root=ROOT, sources=None):
    active_sources = SOURCES if sources is None else sources
    data = root / "data"
    existing = read_local(data / "prompts.json", [])
    verification = read_local(data / "verification.json", {})
    titles = read_local(data / "english-titles.json", {})

    if not active_sources:
        for entry in existing:
            if not ID_RE.fullmatch(entry["id"]):
                raise ValueError(f"Invalid prompt id: {entry['id']}")
            write_if_changed(data / "prompts" / f"{entry['id']}.txt", entry["prompt"].encode("utf-8"))
        print(f"No upstream X feed configured; verified {len(existing)} local prompts from "
              f"{len({entry['creator'].lower() for entry in existing})} creators")
        return 0

    loaded, candidates = discover(active_sources)
    if not loaded:
        print("No source loaded. No files changed.")
        return 1

    published = {
        address[1]
        for entry in existing
        if (address := post_address(entry["post_url"])) is not None
    }
    excluded = set(read_local(data / "excluded-ids.json", []))
    posts, invalid = group_posts(candidates)
    duplicates = len(candidates) - invalid - len(posts)
    results = Counter()
    if invalid:
        results["invalid X URL or creator"] = invalid
    pending = {}
    for post_id, group in sorted(posts.items()):
        if f"x-{post_id}" in excluded:
            results["excluded"] += 1
        elif post_id in published:
            results["already published"] += 1
        elif not any(entry.prompt for entry in group):
            results["no full prompt"] += 1
        else:
            pending[post_id] = group

    unchecked = [post_id for post_id in pending if post_id not in verification]
    added = datetime.now(timezone.utc).date().isoformat()
    new_entries = []
    new_previews = {}
    try:
        with ThreadPoolExecutor(max_workers=8) as pool:
            for post_id, result in zip(unchecked, pool.map(verify_post, unchecked)):
                verification[post_id] = result
            ready = {}
            for post_id, group in pending.items():
                status, entry = choose_entry(post_id, group, verification[post_id], titles, added)
                if entry:
                    ready[post_id] = entry
                else:
                    results[status] += 1
            thumbs = (entry["thumbnail"] for entry in ready.values())
            for entry, preview in zip(ready.values(), pool.map(download_preview, thumbs)):
                if preview:
                    new_entries.append(entry)
                    new_previews[entry["id"]] = preview
                else:
                    results["no thumbnail under 60 KB"] += 1
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"Verification stopped: {error}. No files changed.", flush=True)
        return 1

    entries = existing + new_entries
    for entry in entries:
        if not ID_RE.fullmatch(entry["id"]):
            raise ValueError(f"Invalid prompt id: {entry['id']}")
        write_if_changed(data / "prompts" / f"{entry['id']}.txt", entry["prompt"].encode("utf-8"))
    for entry_id, preview in new_previews.items():
        write_if_changed(root / "previews" / f"{entry_id}.jpg", preview)
    write_if_changed(data / "verification.json", json_bytes(verification))
    write_if_changed(data / "prompts.json", json_bytes(entries))

    print(f"{len(candidates)} candidates; {len(posts)} unique X posts; {duplicates} duplicates")
    print(f"FxTwitter checks: {len(unchecked)} new, {len(pending) - len(unchecked)} cached")
    print(f"X posts verified: {sum(result.get('status') == 'found' for result in verification.values())} found, "
          f"{sum(result.get('status') == 'missing post' for result in verification.values())} missing in cache")
    print(f"Published: {len(new_entries)} new, {len(entries)} total, "
          f"{len({entry['creator'].lower() for entry in entries})} creators")
    for reason, count in sorted(results.items()):
        print(f"{reason}: {count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(sync())
