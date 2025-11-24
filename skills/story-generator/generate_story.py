#!/usr/bin/env python3
"""
Generate a complete webtoon story using Gemini structured output.
Creates the full webtoon.json with characters, locations, chapters, scenes, and segments.

This is a thin CLI wrapper around the capabilities.story_generator module.
"""

import json
import argparse
import sys
import os
import asyncio
from pathlib import Path
from dotenv import load_dotenv

# Add project root to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from capabilities.story_generator import generate_webtoon, StoryGenerationResult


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
    """Print progress messages to stderr."""
    print(message, file=sys.stderr)


async def main_async(args):
    """Async main function."""
    api_key = args.api_key or os.getenv("GEMINI_API_KEY")

    if not api_key:
        print(json.dumps({
            "success": False,
            "error": "API key required. Provide --api-key or set GEMINI_API_KEY in .env"
        }, indent=2), file=sys.stderr)
        sys.exit(1)

    print(f"Using model: {args.model}", file=sys.stderr)
    print(f"Generating story for: {args.title}", file=sys.stderr)

    # Determine output path
    webtoon_id = args.id or args.title.lower().replace(" ", "_").replace("-", "_")
    if args.output:
        output_path = args.output
    else:
        output_path = f"webtoons/{webtoon_id}/webtoon.json"

    # Use the capability layer
    result: StoryGenerationResult = await generate_webtoon(
        title=args.title,
        premise=args.premise,
        genre=args.genre,
        num_chapters=args.chapters,
        output_path=output_path,
        api_key=api_key,
        model=args.model,
        on_progress=progress_callback if args.verbose else None
    )

    if result.success:
        # Update ID in saved file if different from generated
        if args.id and result.webtoon_data.get("id") != args.id:
            result.webtoon_data["id"] = args.id
            Path(output_path).write_text(
                json.dumps(result.webtoon_data, indent=2, default=str)
            )

        print(f"\nSuccess! Webtoon saved to: {output_path}", file=sys.stderr)
        print(f"Characters: {result.num_characters}", file=sys.stderr)
        print(f"Locations: {result.num_locations}", file=sys.stderr)
        print(f"Chapters: {result.num_chapters}", file=sys.stderr)
        print(f"Scenes: {result.num_scenes}", file=sys.stderr)
        print(f"Total segments: {result.num_segments}", file=sys.stderr)

        # Output JSON for piping
        print(json.dumps({
            "success": True,
            "path": output_path,
            "webtoon_id": result.webtoon_id,
            "characters": result.num_characters,
            "locations": result.num_locations,
            "chapters": result.num_chapters,
            "scenes": result.num_scenes,
            "segments": result.num_segments
        }))
    else:
        print(json.dumps({
            "success": False,
            "error": result.error
        }, indent=2), file=sys.stderr)
        sys.exit(1)


def main():
    load_env()

    parser = argparse.ArgumentParser(description="Generate complete webtoon story using Gemini")
    parser.add_argument("--title", required=True, help="Webtoon title")
    parser.add_argument("--premise", required=True, help="Story premise/logline")
    parser.add_argument("--genre", default="fantasy romance", help="Genre (default: fantasy romance)")
    parser.add_argument("--style", default="manhwa style similar to Lore Olympus",
                        help="Art style reference (stored in metadata)")
    parser.add_argument("--chapters", type=int, default=1, help="Number of chapters to generate")
    parser.add_argument("--id", help="Webtoon ID (defaults to snake_case of title)")
    parser.add_argument("--output", help="Output path for webtoon.json")
    parser.add_argument("--api-key", help="Gemini API key (defaults to GEMINI_API_KEY from .env)")
    parser.add_argument("--model", default="gemini-3-pro-preview",
                        help="Gemini model to use")
    parser.add_argument("--verbose", action="store_true", help="Enable verbose output")

    args = parser.parse_args()

    asyncio.run(main_async(args))


if __name__ == "__main__":
    main()
