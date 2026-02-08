"""
Generate niche/trend reports from scraper for_review JSON output.
Usage:
  python report.py [--niche-config niche_config.json] [--exclude-generic] file1_for_review.json [file2_for_review.json ...]
  python report.py --dir ./output
"""
from __future__ import annotations

import argparse
import json
import os
from collections import defaultdict
from pathlib import Path


def load_review_file(path: str) -> tuple[dict, list[dict]]:
    """Load a for_review JSON; return (meta, videos)."""
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    meta = data.get("meta", {})
    videos = data.get("videos", [])
    return meta, videos


def load_niche_config(path: str | None) -> tuple[set[str], dict[str, list[str]]]:
    """Load niche_config.json; return (generic_hashtags, niches dict)."""
    generic: set[str] = set()
    niches: dict[str, list[str]] = {}
    if path and os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            cfg = json.load(f)
        generic = set((cfg.get("generic_hashtags") or []))
        niches = dict(cfg.get("niches") or {})
    return generic, niches


def infer_niches(video: dict, niche_keywords: dict[str, list[str]], generic: set[str]) -> list[str]:
    """Assign video to niches by matching hashtags (excluding generic)."""
    tags = set((video.get("hashtags") or []))
    tags -= generic
    found = []
    for niche, keywords in niche_keywords.items():
        kw_set = {k.lower() for k in keywords}
        if tags & kw_set:
            found.append(niche)
    return found


def run_report(
    paths: list[str],
    niche_config_path: str | None = None,
    exclude_generic: bool = True,
    output_path: str | None = None,
) -> dict:
    """Aggregate one or more for_review JSONs into hashtag/sound/niche counts."""
    generic, niche_keywords = load_niche_config(niche_config_path)
    if not exclude_generic:
        generic = set()

    all_meta = []
    all_videos: list[dict] = []
    seen_ids: set[str] = set()
    for p in paths:
        if not os.path.isfile(p):
            continue
        meta, videos = load_review_file(p)
        meta["_file"] = p
        all_meta.append(meta)
        for v in videos:
            vid = v.get("id")
            if vid is not None:
                key = str(vid)
                if key in seen_ids:
                    continue
                seen_ids.add(key)
            v["_source_file"] = p
            if niche_keywords:
                v["inferred_niches"] = infer_niches(v, niche_keywords, generic)
            all_videos.append(v)

    hashtag_count: dict[str, int] = defaultdict(int)
    music_count: dict[str, int] = defaultdict(int)
    niche_count: dict[str, int] = defaultdict(int)

    for v in all_videos:
        # One video = at most one count per hashtag (unique per video)
        unique_tags = {tag.lower() for tag in (v.get("hashtags") or [])}
        for tag in unique_tags:
            if exclude_generic and tag in generic:
                continue
            hashtag_count[tag] += 1
        music = v.get("music")
        if music:
            title = (music.get("title") or music.get("author") or "unknown").strip() or "unknown"
            music_count[title] += 1
        for niche in v.get("inferred_niches") or []:
            niche_count[niche] += 1

    report = {
        "meta": {
            "files_loaded": paths,
            "total_videos": len(all_videos),
            "scrape_sources": [m.get("source") for m in all_meta],
            "scraped_at": [m.get("scraped_at") for m in all_meta],
            "hashtag_count_meaning": "Number of videos that use this hashtag (one vote per video per unique hashtag).",
            "deduplication": "Videos deduplicated by id across and within files; each video counted once.",
        },
        "hashtag_counts": dict(sorted(hashtag_count.items(), key=lambda x: -x[1])),
        "music_counts": dict(sorted(music_count.items(), key=lambda x: -x[1])),
        "niche_counts": dict(sorted(niche_count.items(), key=lambda x: -x[1])),
    }
    if output_path:
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        print(f"Report written to {output_path}")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Niche/trend report from for_review JSON(s).")
    parser.add_argument("files", nargs="*", help="Paths to *_for_review.json files")
    parser.add_argument("--dir", type=str, help="Directory to scan for *_for_review.json (used if no files given)")
    parser.add_argument("--niche-config", type=str, default="niche_config.json", help="Path to niche_config.json")
    parser.add_argument("--exclude-generic", action="store_true", default=True, help="Exclude generic hashtags in counts (default True)")
    parser.add_argument("--no-exclude-generic", action="store_false", dest="exclude_generic")
    parser.add_argument("--output", "-o", type=str, help="Write report JSON to this path")
    args = parser.parse_args()

    paths = list(args.files)
    if not paths and args.dir:
        base = Path(args.dir)
        paths = [str(p) for p in base.glob("*_for_review.json")]
    if not paths:
        parser.error("Provide at least one *_for_review.json file or --dir to scan.")

    report = run_report(
        paths,
        niche_config_path=args.niche_config,
        exclude_generic=args.exclude_generic,
        output_path=args.output,
    )
    print("Top hashtags:", list(report["hashtag_counts"].items())[:15])
    print("Top music/sounds:", list(report["music_counts"].items())[:10])
    print("Niche counts:", report["niche_counts"])


if __name__ == "__main__":
    main()
