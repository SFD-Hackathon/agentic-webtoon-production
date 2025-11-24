#!/usr/bin/env python3
"""
Regenerate a segment image with full reference context.

Unlike generate_segment.py which requires manually specifying references,
this script automatically:
- Finds the segment in webtoon.json
- Builds references from location, previous scene segments, and character sheets
- Uses the same priority logic as generate_chapter for consistency

Usage:
    python regenerate_segment.py <webtoon_path> <segment_id> [segment_id2 ...] [model]

Examples:
    # Regenerate a single segment
    python regenerate_segment.py webtoons/my_story/webtoon.json ch5_s3_seg02

    # Regenerate multiple segments
    python regenerate_segment.py webtoons/my_story/webtoon.json ch5_s3_seg02 ch5_s3_seg03

    # Specify model (easy or hard)
    python regenerate_segment.py webtoons/my_story/webtoon.json ch5_s3_seg02 hard
"""

import json
import sys
from pathlib import Path

# Add project root to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from capabilities.image_generator import regenerate_segment, ImageGenerationResult


def progress_callback(message: str):
    """Print progress messages."""
    print(f"  {message}")


def main():
    if len(sys.argv) < 3:
        print("Usage: python regenerate_segment.py <webtoon_path> <segment_id> [segment_id2 ...] [model]")
        print("  model: easy (fast) or hard (quality, default)")
        print()
        print("Examples:")
        print("  python regenerate_segment.py webtoons/my_story/webtoon.json ch5_s3_seg02")
        print("  python regenerate_segment.py webtoons/my_story/webtoon.json ch5_s3_seg02 ch5_s3_seg03 hard")
        sys.exit(1)

    webtoon_path = Path(sys.argv[1])

    if not webtoon_path.exists():
        print(f"Error: webtoon.json not found at {webtoon_path}")
        sys.exit(1)

    # Parse remaining arguments - segment IDs and optional model
    remaining_args = sys.argv[2:]

    # Check if last arg is a model specification
    model = "hard"
    if remaining_args and remaining_args[-1] in ["easy", "hard"]:
        model = remaining_args[-1]
        remaining_args = remaining_args[:-1]

    segment_ids = remaining_args

    if not segment_ids:
        print("Error: At least one segment_id is required")
        sys.exit(1)

    print(f"Regenerating {len(segment_ids)} segment(s) from {webtoon_path}")
    print(f"Model: {model}")
    print()

    results = []
    for i, segment_id in enumerate(segment_ids, 1):
        print(f"[{i}/{len(segment_ids)}] Regenerating {segment_id}...")

        result: ImageGenerationResult = regenerate_segment(
            webtoon_path=str(webtoon_path),
            segment_id=segment_id,
            model=model,
            on_progress=progress_callback
        )

        results.append(result)

        if result.success:
            print(f"  ✓ Success: {result.output_path}")
        else:
            print(f"  ✗ Failed: {result.error}")
        print()

    # Summary
    successful = sum(1 for r in results if r.success)
    failed = len(results) - successful

    print("=" * 60)
    print(f"Complete: {successful}/{len(results)} segments regenerated")
    if failed > 0:
        print(f"Failed segments:")
        for r in results:
            if not r.success:
                print(f"  - {r.segment_id}: {r.error}")
    print("=" * 60)

    # Output JSON for the last result (for piping compatibility)
    if len(results) == 1:
        result = results[0]
        output = {
            "success": result.success,
            "segment_id": result.segment_id,
            "output_path": result.output_path if result.success else None,
            "error": result.error if not result.success else None
        }
        print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
