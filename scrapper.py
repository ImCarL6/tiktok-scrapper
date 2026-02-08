from TikTokApi import TikTokApi
import argparse
import asyncio
import json
import os
import re
from datetime import datetime

# Prefer env var; fallback for local dev only (set TIKTOK_MS_TOKEN in production)
MS_TOKEN = os.getenv("TIKTOK_MS_TOKEN", "")
if not MS_TOKEN and os.path.isfile(os.path.join(os.path.dirname(__file__), "ms_token.txt")):
    try:
        with open(os.path.join(os.path.dirname(__file__), "ms_token.txt"), encoding="utf-8") as f:
            MS_TOKEN = f.read().strip()
    except Exception:
        pass


def export_to_json(videos: list, filepath: str = "trending_videos.json") -> None:
    """Export video data to a JSON file."""
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(videos, f, indent=2, ensure_ascii=False)
    print(f"Exported {len(videos)} videos to {filepath}")


def export_to_txt(videos: list, filepath: str = "trending_videos.txt") -> None:
    """Export a readable summary of videos to a TXT file."""
    lines = []
    for i, v in enumerate(videos, 1):
        author = v.get("author", {}) or {}
        author_name = author.get("unique_id") or author.get("nickname") or "unknown"
        desc = (v.get("desc") or "").replace("\n", " ")
        vid_id = v.get("id", "?")
        lines.append(f"{i}. @{author_name} | id: {vid_id}\n   {desc}\n")
    with open(filepath, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"Exported {len(videos)} videos to {filepath}")


def _hashtags_from_video(v: dict) -> list[str]:
    """Extract unique hashtag names from challenges (and desc if needed)."""
    tags = set()
    for c in v.get("challenges") or []:
        name = (c.get("title") or c.get("hashtagName") or "").strip()
        if name:
            tags.add(name.lower())
    desc = (v.get("desc") or "") or ""
    for m in re.finditer(r"#(\w+)", desc, re.IGNORECASE):
        tags.add(m.group(1).lower())
    return sorted(tags)


def build_videos_for_review(videos: list) -> list[dict]:
    """Build a structured list of video objects for human/algorithm review and categorization."""
    base_url = "https://www.tiktok.com"
    out = []
    for v in videos:
        author = v.get("author", {}) or {}
        username = author.get("uniqueId") or author.get("unique_id") or "unknown"
        vid_id = v.get("id")
        if not vid_id:
            continue
        url = f"{base_url}/@{username}/video/{vid_id}"
        music = v.get("music") or {}
        stats = v.get("stats") or {}
        out.append({
            "url": url,
            "id": vid_id,
            "author": {
                "username": username,
                "nickname": (author.get("nickname") or "").strip() or None,
            },
            "description": (v.get("desc") or "").strip() or None,
            "hashtags": _hashtags_from_video(v),
            "music": {
                "title": (music.get("title") or "").strip() or None,
                "author": (music.get("authorName") or "").strip() or None,
                "album": (music.get("album") or "").strip() or None,
            } if music else None,
            "stats": {
                "plays": stats.get("playCount"),
                "likes": stats.get("diggCount") or stats.get("heartCount"),
                "comments": stats.get("commentCount"),
                "shares": stats.get("shareCount"),
                "saves": stats.get("collectCount"),
            },
            "createTime": v.get("createTime"),
        })
    return out


def export_videos_for_review_json(
    videos: list,
    filepath: str = "trending_videos_for_review.json",
    *,
    source: str = "trending",
    scraped_at: str | None = None,
    source_detail: str | None = None,
) -> None:
    """Export an organized JSON for human review and categorization by subject/niche."""
    structured = build_videos_for_review(videos)
    scraped_at = scraped_at or datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
    meta = {
        "total_videos": len(structured),
        "source": source,
        "scraped_at": scraped_at,
        "purpose": "Human review and categorization by subject/niche using hashtags, description, and music.",
    }
    if source_detail:
        meta["source_detail"] = source_detail  # e.g. hashtag name or search query
    payload = {"meta": meta, "videos": structured}
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    print(f"Exported {len(structured)} videos for review to {filepath}")


def _dedupe_videos_by_id(videos: list[dict]) -> list[dict]:
    """Keep first occurrence of each video by id. Removes duplicates from API."""
    seen: set[str] = set()
    out = []
    for v in videos:
        vid = v.get("id")
        if vid is None:
            out.append(v)
            continue
        key = str(vid)
        if key in seen:
            continue
        seen.add(key)
        out.append(v)
    return out


async def fetch_trending(api: TikTokApi, count: int) -> list[dict]:
    """Fetch trending FYP videos (deduplicated by video id)."""
    videos = []
    async for video in api.trending.videos(count=count):
        videos.append(video.as_dict)
    return _dedupe_videos_by_id(videos)


async def fetch_hashtag(api: TikTokApi, hashtag_name: str, count: int) -> list[dict]:
    """Fetch videos by hashtag (without #). Deduplicated by video id."""
    videos = []
    name = hashtag_name.strip().lstrip("#")
    hashtag = api.hashtag(name=name)
    async for video in hashtag.videos(count=count):
        videos.append(video.as_dict)
    return _dedupe_videos_by_id(videos)


async def run_scraper(
    source: str = "trending",
    count: int = 30,
    hashtag: str | None = None,
    output_dir: str = ".",
) -> None:
    """Create session, fetch from source, and export with scraped_at and source in meta."""
    if not MS_TOKEN:
        raise SystemExit("Set TIKTOK_MS_TOKEN (env) or add ms_token.txt with your ms_token.")
    scraped_at = datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    async with TikTokApi() as api:
        await api.create_sessions(
            ms_tokens=[MS_TOKEN],
            num_sessions=1,
            sleep_after=3,
            browser=os.getenv("TIKTOK_BROWSER", "chromium"),
        )
        if source == "hashtag":
            if not hashtag:
                raise SystemExit("--hashtag required when source is 'hashtag'.")
            videos = await fetch_hashtag(api, hashtag, count)
            source_detail = hashtag.strip().lstrip("#")
            prefix = f"hashtag_{source_detail}_{timestamp}".replace(" ", "_")
        else:
            videos = await fetch_trending(api, count)
            source_detail = None
            prefix = f"trending_{timestamp}"
        if not videos:
            print("No videos to export.")
            return
        os.makedirs(output_dir, exist_ok=True)
        export_to_json(videos, os.path.join(output_dir, f"{prefix}.json"))
        export_to_txt(videos, os.path.join(output_dir, f"{prefix}.txt"))
        export_videos_for_review_json(
            videos,
            os.path.join(output_dir, f"{prefix}_for_review.json"),
            source=source,
            scraped_at=scraped_at,
            source_detail=source_detail,
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="TikTok scraper for trending or hashtag videos.")
    parser.add_argument(
        "--source",
        choices=["trending", "hashtag"],
        default="trending",
        help="Data source: trending FYP or hashtag",
    )
    parser.add_argument("--count", type=int, default=30, help="Max number of videos to fetch (default 30)")
    parser.add_argument("--hashtag", type=str, default=None, help="Hashtag name (without #) when source=hashtag")
    parser.add_argument("--output-dir", type=str, default=".", help="Directory for output files (default: current)")
    args = parser.parse_args()
    asyncio.run(run_scraper(source=args.source, count=args.count, hashtag=args.hashtag, output_dir=args.output_dir))


if __name__ == "__main__":
    main()