#!/usr/bin/env python3
"""
Batch generate all segments for a chapter with metadata tracking and intra-scene consistency.

This is a thin CLI wrapper around the capabilities.image_generator module.
"""

import json
import sys
from pathlib import Path

# Add project root to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from capabilities.image_generator import generate_chapter, ImageGenerationResult, ChapterGenerationResult


def progress_callback(current: int, total: int, message: str):
    """Print progress to console."""
    print(f"\n[{current}/{total}] {message}")


def segment_complete_callback(result: ImageGenerationResult):
    """Print result after each segment."""
    if result.success:
        print(f"✓ Success: {result.segment_id}")
    else:
        print(f"✗ Failed: {result.segment_id} - {result.error}")


def main():
    if len(sys.argv) < 2:
        print("Usage: python generate_chapter.py <webtoon_path> [chapter_number] [model]")
        print("  model: easy (default) or hard (gemini-3-pro-image-preview)")
        sys.exit(1)

    webtoon_path = Path(sys.argv[1])
    chapter_num = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    model = sys.argv[3] if len(sys.argv) > 3 else "hard"

    # Load webtoon to display info
    webtoon = json.loads(webtoon_path.read_text())

    # Find chapter
    chapter = None
    for ch in webtoon["chapters"]:
        if ch["number"] == chapter_num:
            chapter = ch
            break

    if not chapter:
        print(f"Chapter {chapter_num} not found")
        sys.exit(1)

    # Count total segments
    total_segments = sum(len(scene["segments"]) for scene in chapter["scenes"])

    print(f"Generating {total_segments} segments for Chapter {chapter_num}: {chapter['title']}")
    print(f"Using model: {model}")

    # Use the capability layer
    result: ChapterGenerationResult = generate_chapter(
        webtoon_path=str(webtoon_path),
        chapter_number=chapter_num,
        model=model,
        on_progress=progress_callback,
        on_segment_complete=segment_complete_callback
    )

    print(f"\n{'='*60}")
    print(f"Complete: {result.successful_segments}/{result.total_segments} segments generated")
    print(f"Time: {result.duration_seconds:.1f}s ({result.duration_seconds/max(result.total_segments, 1):.1f}s per segment)")
    print(f"Output: {result.output_dir}")
    print(f"Metadata: {result.metadata_dir}")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
