#!/usr/bin/env python3
"""
Generate cover images for webtoons.

Usage:
    # Generate series cover only
    python skills/cover-generator/generate_cover.py webtoons/my_webtoon/webtoon.json --series

    # Generate all chapter covers
    python skills/cover-generator/generate_cover.py webtoons/my_webtoon/webtoon.json --chapters

    # Generate specific chapter cover
    python skills/cover-generator/generate_cover.py webtoons/my_webtoon/webtoon.json --chapter 1

    # Generate all covers (series + chapters)
    python skills/cover-generator/generate_cover.py webtoons/my_webtoon/webtoon.json --all
"""

import json
import argparse
import sys
from pathlib import Path
from dotenv import load_dotenv

# Add project root to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from capabilities.cover_generator import (
    generate_series_cover,
    generate_chapter_cover,
    generate_all_covers
)


def load_env():
    """Load environment variables from .env file."""
    env_path = Path.cwd() / '.env'
    if env_path.exists():
        load_dotenv(env_path)
    else:
        parent_env = Path.cwd().parent / '.env'
        if parent_env.exists():
            load_dotenv(parent_env)


def progress_callback(message: str):
    """Print progress messages."""
    print(f"  {message}")


def main():
    load_env()

    parser = argparse.ArgumentParser(
        description="Generate cover images for webtoons",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Generate series cover only
  python skills/cover-generator/generate_cover.py webtoons/my_webtoon/webtoon.json --series

  # Generate all chapter covers
  python skills/cover-generator/generate_cover.py webtoons/my_webtoon/webtoon.json --chapters

  # Generate specific chapter cover
  python skills/cover-generator/generate_cover.py webtoons/my_webtoon/webtoon.json --chapter 1

  # Generate all covers (series + chapters)
  python skills/cover-generator/generate_cover.py webtoons/my_webtoon/webtoon.json --all

  # Use easy model (faster, lower quality)
  python skills/cover-generator/generate_cover.py webtoons/my_webtoon/webtoon.json --all --model easy
        """
    )
    parser.add_argument("webtoon", help="Path to webtoon.json")
    parser.add_argument("--series", action="store_true", help="Generate series cover")
    parser.add_argument("--chapters", action="store_true", help="Generate all chapter covers")
    parser.add_argument("--chapter", type=int, help="Generate specific chapter cover")
    parser.add_argument("--all", action="store_true", help="Generate all covers (series + chapters)")
    parser.add_argument("--model", default="hard", choices=["easy", "hard"],
                        help="Model to use (default: hard)")

    args = parser.parse_args()

    # Validate arguments
    if not any([args.series, args.chapters, args.chapter, args.all]):
        print("Error: Must specify --series, --chapters, --chapter N, or --all")
        sys.exit(1)

    webtoon_path = Path(args.webtoon)
    if not webtoon_path.exists():
        print(f"Error: Webtoon not found: {webtoon_path}")
        sys.exit(1)

    webtoon = json.loads(webtoon_path.read_text())
    print(f"Generating covers for: {webtoon.get('title', 'Untitled')}")
    print(f"Model: {args.model}")
    print("=" * 50)

    if args.all:
        print("\nGenerating all covers...")
        results = generate_all_covers(
            webtoon_path=str(webtoon_path),
            model=args.model,
            include_series=True,
            include_chapters=True,
            on_progress=progress_callback
        )

        # Print summary
        print("\n" + "=" * 50)
        print("SUMMARY")
        print("=" * 50)

        if results["series_cover"]:
            sc = results["series_cover"]
            if sc["success"]:
                print(f"✓ Series cover: {sc['output_path']}")
            else:
                print(f"✗ Series cover failed: {sc['error']}")

        for cc in results.get("chapter_covers", []):
            if cc["success"]:
                print(f"✓ Chapter cover: {cc['output_path']}")
            else:
                print(f"✗ Chapter cover failed: {cc['error']}")

    elif args.series:
        print("\nGenerating series cover...")
        result = generate_series_cover(
            webtoon_path=str(webtoon_path),
            model=args.model,
            on_progress=progress_callback
        )

        if result.success:
            print(f"\n✓ Success: {result.output_path}")
        else:
            print(f"\n✗ Failed: {result.error}")
            sys.exit(1)

    elif args.chapter:
        print(f"\nGenerating Chapter {args.chapter} cover...")
        result = generate_chapter_cover(
            webtoon_path=str(webtoon_path),
            chapter_number=args.chapter,
            model=args.model,
            on_progress=progress_callback
        )

        if result.success:
            print(f"\n✓ Success: {result.output_path}")
        else:
            print(f"\n✗ Failed: {result.error}")
            sys.exit(1)

    elif args.chapters:
        print("\nGenerating chapter covers...")
        chapters = webtoon.get("chapters", [])

        for chapter in chapters:
            ch_num = chapter.get("number")
            print(f"\nChapter {ch_num}: {chapter.get('title', '')}...")

            result = generate_chapter_cover(
                webtoon_path=str(webtoon_path),
                chapter_number=ch_num,
                model=args.model,
                on_progress=progress_callback
            )

            if result.success:
                print(f"  ✓ Success: {result.output_path}")
            else:
                print(f"  ✗ Failed: {result.error}")


if __name__ == "__main__":
    main()
