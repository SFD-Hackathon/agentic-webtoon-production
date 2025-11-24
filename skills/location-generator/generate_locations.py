#!/usr/bin/env python3
"""
Batch generate all location reference images from a webtoon.json file.

This is a thin CLI wrapper around the capabilities.location_generator module.
"""

import json
import sys
from pathlib import Path

# Add project root to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from capabilities.location_generator import generate_locations_batch, LocationGenerationResult


def progress_callback(current: int, total: int, message: str):
    """Print progress to console."""
    print(f"\n[{current}/{total}] {message}")


def location_complete_callback(result: LocationGenerationResult):
    """Print result after each location."""
    if result.success:
        print(f"✓ Success: {result.location_id}")
    else:
        print(f"✗ Failed: {result.location_id} - {result.error}")


def main():
    if len(sys.argv) < 2:
        print("Usage: python generate_locations.py <webtoon_path> [model]")
        print("  model: easy or hard (default: hard)")
        sys.exit(1)

    webtoon_path = Path(sys.argv[1])
    model = sys.argv[2] if len(sys.argv) > 2 else "hard"

    # Load webtoon to get count
    webtoon = json.loads(webtoon_path.read_text())
    locations = webtoon.get("locations", [])

    if not locations:
        print("No locations found in webtoon.json")
        sys.exit(0)

    print(f"Generating {len(locations)} location reference images")
    print(f"Using model: {model}")

    # Use the capability layer
    result = generate_locations_batch(
        webtoon_path=str(webtoon_path),
        model=model,
        on_progress=progress_callback,
        on_location_complete=location_complete_callback
    )

    print(f"\n{'='*60}")
    print(f"Complete: {result.successful}/{result.total_locations} locations generated")
    print(f"Time: {result.duration_seconds:.1f}s ({result.duration_seconds/max(result.total_locations, 1):.1f}s per location)")
    print(f"Output: {result.output_dir}")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
