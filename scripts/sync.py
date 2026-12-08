#!/usr/bin/env python3
import json
import re
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timezone
from html import unescape
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit, urlunsplit
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
RAW = "https://raw.githubusercontent.com/"
AVP = "https://awesomevideoprompts.com"
FX = "https://api.fxtwitter.com/status/"
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
MAX_PREVIEW_BYTES = 60_000
POST_PATH = re.compile(r"/([A-Za-z0-9_]{1,15})/status/([0-9]+)(?:/.*)?")
X_URL = re.compile(r"https?://(?:www\.)?(?:x|twitter)\.com/([A-Za-z0-9_]{1,15})/status/([0-9]+)")
EAST_ASIAN = re.compile(r"[\u3040-\u30ff\u3400-\u9fff]")
PROMPT_HEADER = re.compile(
    r"(?im)^[ \t]*(?:\*\*)?(?:prompt(?:[ \t]+(?:below|here))?|提示[词詞]|プロンプト)"
    r"[ \t]*(?:\*\*)?(?:[👇⬇↓️：:]+[ \t]*(?:\*\*)?[ \t]*|$)"
)
PROMPT_START = re.compile(r"(?im)^(?:create|generate|use (?:the|this|@)|animate|make a)\s+")
BLOCK_PROMPT = re.compile(
    r"(?ims)(?:^#{2,4}[^\n]*prompt[^\n]*|\*\*prompt:?\*\*|^-\s*prompt:)\s*\n+```[^\n]*\n(.+?)\n```"
)
PURE_T2V = re.compile(r"(?i)\bpure text[- ]to[- ]video\b|\bdo not upload reference\b")
REFS = re.compile(
    r"(?i)@\s*(?:image|图|画像|video|audio|\[?char)|[<\[]+(?:image|video|audio)[ _]*\d"
    r"|\{\{\s*(?:mixed|@)|\b(?:reference|uploaded|provided) (?:images?|video|audio|photo|storyboard)\b"
    r"|\b(?:preserve all original footage|edit this|input video|from the provided video|character reference|3×3 storyboard|3x3 storyboard)\b"
)
IMAGE_START = re.compile(
    r"(?i)\b(?:start(?:ing)?|first|opening|last) frame\b|\b(?:i2v|image[- ]to[- ]video)\b"
    r"|^T2I:|首帧|ファーストフレーム"
)
OTHER_REFERENCE = re.compile(
    r"(?i)@(?:video|audio)|\b(?:reference|uploaded|provided|input) (?:video|audio)\b"
    r"|\b(?:preserve all original footage|edit this|multi-turn)\b|参考(?:视频|音频)"
)
WEB_LINK = re.compile(r"(?i)(?:https?://\S+|(?<![A-Za-z0-9_])www\.[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+)")
PROMO_AD = re.compile(
    r"(?i)(?:\b(?:made with|generated (?:with|on|using)|try (?:it|this) (?:for free )?(?:on|at))\s+"
    r"(?:@[A-Za-z0-9_]+|[A-Za-z0-9-]+\.(?:ai|com|io|app|co|org))\b"
    r"|\b(?:promo code|discount code|coupon code|link in bio|dm me for)\b)"
)
OTHER_MODEL = re.compile(
    r"(?i)\b(?:seedance|kling|sora|runway|hailuo|minimax|pika|luma|wan\s*2|magi-?2|pixverse|grok\s+imagine)\b"
)
OMNI_MENTION = re.compile(
    r"(?i)\b(?:gemini\s*omni|omni\s*flash|omni\s*1\.[012]|gemini\s*flash|veo\s*4|google\s*omni|@googledeepmind|deepmind|google\s*flow)\b"
)

# Closed mapping from upstream source category/tag names to gallery categories.
CATEGORIES = {
    "music-videos": ("music-video", "music-videos", "dance", "music", "concert", "singing", "performance"),
    "action": ("action", "martial-arts", "sports", "racing", "war", "disaster", "gaming", "adventure", "mecha", "combat", "chase", "fitness"),
    "short-films": ("short-films", "short-film", "drama", "romance", "emotional", "horror", "historical", "sci-fi", "apocalypse", "documentary", "multi-shot", "cinematic", "storytelling", "stories-and-characters", "dark"),
    "animation": ("animation", "anime", "3d", "fantasy", "chinese-fantasy", "surreal", "dreamy", "pixar", "stop-motion", "claymation", "cgi", "character"),
    "ads-fashion": ("advertisement", "advertising", "ad", "commercial", "product-video", "product-commercials", "ads-and-commerce", "fashion", "beauty", "luxury", "automotive", "car", "catwalk", "minimalist", "phone"),
    "dialogue-comedy": ("dialogue", "dialogue-lip-sync", "comedy", "humor", "lip-sync", "dubbing", "interview", "speech"),
    "everyday-life": ("vlog", "lifestyle", "food", "nature", "travel", "animals", "animal", "ocean", "water", "forest", "flower", "mountain", "snow", "sunset", "landscape", "indoor", "cityscape", "urban", "night", "portrait", "bright", "vintage", "sfx-ambience"),
    "camera-effects": ("camera-and-editing", "video-editing", "preserve-and-transform-editing", "reference-control", "omni-reference", "vfx-object-interaction", "temporal-speed-control", "reference-motion-transfer", "environment-reconstruction", "macro", "tilt-shift", "timelapse", "aerial", "drone", "first-person", "pov", "fpv", "transformation", "closeup", "motion", "futuristic", "space", "creative", "ai-art", "visual-effects", "vfx"),
    "more": (),
}
CATEGORY_BY_SOURCE = {source: category for category, keys in CATEGORIES.items() for source in keys}
CATEGORY_PRIORITY = (
    "music-videos",
    "dialogue-comedy",
    "ads-fashion",
    "action",
    "animation",
    "camera-effects",
    "everyday-life",
    "short-films",
)
LANGUAGES = {"zh": "zh-CN", "zh-cn": "zh-CN", "中文": "zh-CN", "english": "en", "日本語": "ja"}
MODES = {"t2v": "t2v", "i2v": "i2v", "omni-ref": "reference", "reference": "reference", "video-editing": "reference"}
RATIOS = {(21, 9): "21:9", (16, 9): "16:9", (4, 3): "4:3", (1, 1): "1:1", (3, 4): "3:4", (9, 16): "9:16"}


@dataclass(frozen=True)
class Source:
    url: str
    kind: str
    prompt_from_block: bool = False
    default_category: str = ""
    default_mode: str = ""


@dataclass(frozen=True)
class Candidate:
    post_url: str
    creator: str
    title: str
    category: str
    prompt: str = ""
    mode: str = ""
    language: str = ""
    from_post_text: bool = False
    media_hint: str = ""
    tags: tuple = ()


SOURCES = (
    Source(AVP + "/en/models/geminiomniflash", "avp"),
    Source(AVP + "/en/models/geminiomniflash/p/2", "avp"),
    Source(AVP + "/en/models/geminiomniflash/p/3", "avp"),
    Source(AVP + "/en/models/geminiomniflash/p/4", "avp"),
    Source(RAW + "YouMind-OpenLab/awesome-gemini-omni/HEAD/README.md", "markdown", prompt_from_block=True),
    Source(RAW + "EchoSell/awesome-gemini-omni-prompts/HEAD/cases/video-generation.md", "markdown", prompt_from_block=True),
    Source(RAW + "EchoSell/awesome-gemini-omni-prompts/HEAD/cases/video-editing.md", "markdown", prompt_from_block=True, default_category="video-editing", default_mode="reference"),
    Source(RAW + "imagineVid/Awesome-gemini-omni-prompts-and-skills/HEAD/README.md", "markdown", prompt_from_block=True),
    Source(RAW + "ZeroLu/awesome-gemini-omni/HEAD/prompts/x-bookmarks.md", "markdown", prompt_from_block=True),
    Source(RAW + "Evolink-AI/awesome-gemini-omni-1.2-flash-API-guide-and-prompt/HEAD/README.md", "markdown"),
    Source(RAW + "cnemri/awesome-gemini-omni/HEAD/README.md", "markdown"),
    Source(RAW + "free-gemini-omni/awesome-gemini-omni-prompts/HEAD/README.md", "markdown"),
    Source(RAW + "GoEnhanceAI/awesome-gemini-omni-flash/HEAD/README.md", "markdown"),
    Source(RAW + "seaimagineai/awesome-gemini-omni-prompts/HEAD/README.md", "markdown"),
)


def request_bytes(url, limit=5_000_000):
    request = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/json,*/*"})
    with urlopen(request, timeout=25) as response:
        return response.read(limit)


def request_text(url):
    return request_bytes(url).decode("utf-8", errors="replace")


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
    return bool(isinstance(text, str) and (WEB_LINK.search(text) or PROMO_AD.search(text)))


def prompt_from_caption(text):
    marker = PROMPT_HEADER.search(text)
    start = PROMPT_START.search(text)
    if not marker and not start:
        return ""
    offset = marker.end() if marker else start.start()
    return full_prompt(re.sub(r"(?:\s+https://t\.co/\S+)+\s*$", "", text[offset:]))


def clean_title(text):
    text = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", text)
    text = re.sub(r"^(?:Case\s*\d+:\s*|\d+\.\s*|[①②③④⑤⑥⑦⑧⑨⑩]\s*)", "", text).strip()
    text = re.sub(r"\s*\(by\s+@?[^)]+\)\s*$", "", text).strip()
    return text


def parse_avp_detail(slug, html):
    sid = slug.split("-", 1)[0]
    body = re.search(r'<div class="copy-body"[^>]*>(.*?)</div>', html, re.S)
    prompt = ""
    if body:
        prompt = unescape(re.sub(r"<[^>]+>", "\n", body.group(1))).strip()
        prompt = re.sub(r"\n{3,}", "\n\n", prompt)
    heading = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S)
    title = clean_title(unescape(re.sub(r"<[^>]+>", "", heading.group(1))).strip()) if heading else ""
    tags_block = re.search(r'class="meta-value meta-tags">(.*?)</div>', html, re.S)
    tags = tuple(re.findall(r"/en/tags/([a-z0-9-]+)", tags_block.group(1))) if tags_block else ()
    return Candidate(
        f"https://x.com/i/status/{sid}",
        "i",
        title,
        tags[0] if tags else "",
        full_prompt(prompt),
        from_post_text=True,
        tags=tags,
    )


def read_avp_listing(source, skip_ids=frozenset()):
    html = request_text(source.url)
    slugs = list(dict.fromkeys(re.findall(r"/en/prompts/([0-9]+-[a-z0-9-]+)", html)))
    if not slugs:
        return []
    to_fetch = []
    candidates = []
    for slug in slugs:
        sid = slug.split("-", 1)[0]
        if sid in skip_ids:
            candidates.append(Candidate(f"https://x.com/i/status/{sid}", "i", "", ""))
        else:
            to_fetch.append(slug)

    def fetch_one(slug):
        try:
            return parse_avp_detail(slug, request_text(f"{AVP}/en/prompts/{slug}"))
        except (OSError, ValueError):
            return None

    with ThreadPoolExecutor(max_workers=8) as pool:
        for candidate in pool.map(fetch_one, to_fetch):
            if candidate is not None:
                candidates.append(candidate)
    return candidates


def read_markdown(source, skip_ids=frozenset()):
    text = request_text(source.url)
    candidates = []
    for section in re.split(r"(?m)(?=^### )", text):
        heading = re.match(r"^###\s+([^\n]+)", section)
        title = clean_title(heading.group(1)) if heading else ""
        cat_match = re.search(r"(?im)^\s*-\s*\*\*Category:\*\*\s*(.+)$", section)
        category = re.sub(r"[^a-z0-9]+", "-", cat_match.group(1).strip().lower()).strip("-") if cat_match else source.default_category
        lang_match = re.search(r"img\.shields\.io/badge/lang-([^-\s\"')]+)", section)
        language = LANGUAGES.get(lang_match.group(1).lower(), "") if lang_match else ""
        prompt = ""
        if source.prompt_from_block:
            block = BLOCK_PROMPT.search(section)
            prompt = full_prompt(block.group(1)) if block else ""
        links = list(dict.fromkeys(X_URL.findall(section)))
        if len(links) == 1:
            user, sid = links[0]
            candidates.append(
                Candidate(
                    f"https://x.com/{user}/status/{sid}",
                    user,
                    title,
                    category,
                    prompt,
                    source.default_mode,
                    language,
                    from_post_text=True,
                )
            )
        else:
            for user, sid in links:
                candidates.append(
                    Candidate(
                        f"https://x.com/{user}/status/{sid}",
                        user,
                        "",
                        source.default_category,
                        "",
                        source.default_mode,
                        from_post_text=True,
                    )
                )
    return candidates


READERS = {"avp": read_avp_listing, "markdown": read_markdown}


def discover(sources, skip_ids=frozenset()):
    candidates = []
    loaded = 0
    for source in sources:
        try:
            if isinstance(source, Source):
                found = list(READERS[source.kind](source, skip_ids))
                label = source.url
            else:
                url, read = source
                label = url
                rows = read_json(url)
                if not isinstance(rows, list):
                    raise ValueError("expected a JSON list")
                found = list(read(rows))
        except (OSError, ValueError, KeyError, TypeError) as error:
            print(f"Source skipped {source.url if isinstance(source, Source) else source[0]}: {error}", flush=True)
            continue
        loaded += 1
        candidates.extend(found)
        print(f"Source loaded {label}: {len(found)} candidates", flush=True)
    return loaded, candidates


def group_posts(candidates):
    posts = defaultdict(list)
    invalid = 0
    for candidate in candidates:
        address = post_address(candidate.post_url)
        if not address:
            invalid += 1
            continue
        handle, post_id = address
        if handle.lower() != "i" and candidate.creator and handle.lower() != candidate.creator.lower():
            invalid += 1
            continue
        posts[post_id].append(candidate)
    return posts, invalid


def verify_post(post_id):
    try:
        result = read_json(FX + post_id)
    except HTTPError as error:
        if error.code in {404, 410}:
            return {"status": "missing post"}
        raise
    if result.get("code") in {404, 410} or "tweet" not in result:
        return {"status": "missing post"}
    tweet = result["tweet"]
    if str(tweet["id"]) != post_id:
        raise ValueError(f"FxTwitter returned a different post for {post_id}")
    media = tweet.get("media") or {}
    videos = []
    for video in media.get("videos", []):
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
    return {
        "status": "found", "creator": tweet["author"]["screen_name"],
        "videos": videos, "photos": len(media.get("photos", [])),
        "language": tweet.get("lang") or "und",
        "text": tweet.get("text") or "",
        "prompt": prompt_from_caption(tweet.get("text") or ""),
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


def prompt_mode(candidates, prompt, verified=None):
    declared = next((MODES[entry.mode] for entry in candidates if entry.mode in MODES), "")
    if declared in {"i2v", "reference"}:
        return declared
    if PURE_T2V.search(prompt):
        return "t2v"
    if OTHER_REFERENCE.search(prompt):
        return "reference"
    if IMAGE_START.search(prompt) and not REFS.search(prompt):
        return "i2v"
    if REFS.search(prompt):
        return "reference"
    if verified and verified.get("photos", 0) > 0:
        return "i2v"
    return "t2v"


def prompt_category(candidates):
    raw_keys = []
    for entry in candidates:
        if entry.tags:
            raw_keys.extend(entry.tags)
        elif entry.category:
            raw_keys.append(entry.category)
    mapped = {CATEGORY_BY_SOURCE[key] for key in raw_keys if key in CATEGORY_BY_SOURCE}
    for category in CATEGORY_PRIORITY:
        if category in mapped:
            return category
    return "more"


def is_other_model_only(text):
    return bool(text and OTHER_MODEL.search(text) and not OMNI_MENTION.search(text))


def choose_entry(post_id, candidates, verified, titles, added):
    if verified["status"] != "found":
        return verified["status"], None
    creator = verified["creator"]
    matched = [
        entry for entry in candidates
        if not entry.creator or entry.creator.lower() in {"i", creator.lower()}
    ]
    if not matched:
        return "author mismatch", None
    if is_other_model_only(verified.get("text", "")):
        return "non-Gemini-Omni post", None
    videos = verified["videos"]
    if not videos:
        return "no creator video and thumbnail", None
    selected = next((entry for entry in matched if entry.prompt), None)
    prompt = selected.prompt if selected else verified["prompt"]
    if not prompt:
        return "no full prompt", None
    if any(prompt_has_web_link(text) for text in (verified.get("prompt", ""), *(entry.prompt for entry in matched))):
        return "prompt contains web link", None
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
        "id": f"x-{post_id}", "title": title, "category": prompt_category(matched),
        "mode": prompt_mode(matched, prompt, verified),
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
    data = root / "data"
    existing = read_local(data / "prompts.json", [])
    verification = read_local(data / "verification.json", {})
    titles = read_local(data / "english-titles.json", {})
    published = {
        address[1]
        for entry in existing
        if (address := post_address(entry["post_url"])) is not None
    }

    loaded, candidates = discover(SOURCES if sources is None else sources, skip_ids=published)
    if not loaded:
        print("No source loaded. No files changed.")
        return 1

    posts, invalid = group_posts(candidates)
    duplicates = len(candidates) - invalid - len(posts)
    results = Counter()
    if invalid:
        results["invalid X URL or creator"] = invalid
    pending = {}
    for post_id, group in sorted(posts.items()):
        if post_id in published:
            results["already published"] += 1
        elif not any(entry.prompt or entry.from_post_text for entry in group):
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
        write_if_changed(data / "prompts" / f"{entry['id']}.txt", entry["prompt"].encode("utf-8"))
    for entry_id, preview in new_previews.items():
        write_if_changed(root / "previews" / f"{entry_id}.jpg", preview)
    write_if_changed(data / "verification.json", json_bytes(verification))
    write_if_changed(data / "prompts.json", json_bytes(entries))

    print(f"{len(candidates)} candidates; {len(posts)} unique X posts; {duplicates} duplicates")
    print(f"FxTwitter checks: {len(unchecked)} new, {len(pending) - len(unchecked)} cached")
    print(f"X posts verified: {sum(result['status'] == 'found' for result in verification.values())} found, "
          f"{sum(result['status'] == 'missing post' for result in verification.values())} missing in cache")
    print(f"Published: {len(new_entries)} new, {len(entries)} total, "
          f"{len({entry['creator'].lower() for entry in entries})} creators")
    for reason, count in sorted(results.items()):
        print(f"{reason}: {count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(sync())
