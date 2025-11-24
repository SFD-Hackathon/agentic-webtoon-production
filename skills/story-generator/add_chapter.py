#!/usr/bin/env python3
"""
Add a new chapter to an existing webtoon using Gemini structured output.

This script generates a new chapter that continues the story from existing chapters,
maintaining character consistency and plot continuity.

Usage:
    python skills/story-generator/add_chapter.py webtoons/my_webtoon/webtoon.json
    python skills/story-generator/add_chapter.py webtoons/my_webtoon/webtoon.json --chapter 5
    python skills/story-generator/add_chapter.py webtoons/my_webtoon/webtoon.json --model gemini-2.5-pro-preview-06-05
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

from capabilities.story_generator import StoryGenerator, GenCharacter, GenLocation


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


async def add_chapter(
    webtoon_path: Path,
    chapter_number: int = None,
    api_key: str = None,
    model: str = "gemini-2.5-pro-preview-06-05",
    verbose: bool = False
) -> dict:
    """
    Add a new chapter to an existing webtoon.

    Args:
        webtoon_path: Path to webtoon.json
        chapter_number: Chapter number to generate (defaults to next chapter)
        api_key: Gemini API key
        model: Gemini model to use
        verbose: Enable verbose output

    Returns:
        Result dict with success status and chapter info
    """
    # Load existing webtoon
    if not webtoon_path.exists():
        return {"success": False, "error": f"Webtoon not found: {webtoon_path}"}

    data = json.loads(webtoon_path.read_text())

    title = data['title']
    premise = data['premise']
    genre = data.get('genre', 'fantasy romance')

    # Determine chapter number
    existing_chapters = data.get('chapters', [])
    if chapter_number is None:
        chapter_number = len(existing_chapters) + 1

    # Check if chapter already exists
    for ch in existing_chapters:
        if ch['number'] == chapter_number:
            return {"success": False, "error": f"Chapter {chapter_number} already exists"}

    # Convert characters to GenCharacter
    characters = []
    for c in data.get('characters', []):
        characters.append(GenCharacter(
            id=c['id'],
            name=c['name'],
            first_name=c.get('first_name'),
            last_name=c.get('last_name'),
            nickname=c.get('nickname'),
            description=c['description'],
            visual_traits=c['visual_traits'],
            age=c.get('age'),
            main=c.get('main', False)
        ))

    # Convert locations to GenLocation
    locations = []
    for l in data.get('locations', []):
        locations.append(GenLocation(
            id=l['id'],
            name=l['name'],
            description=l['description']
        ))

    # Get previous chapters for context
    previous_chapters = []
    for ch in existing_chapters:
        prev_ch = {
            'number': ch['number'],
            'title': ch['title'],
            'synopsis': ch['synopsis'],
            'scenes': [
                {'title': s.get('title'), 'summary': s.get('summary')}
                for s in ch.get('scenes', [])
            ]
        }
        previous_chapters.append(prev_ch)

    if verbose:
        print(f"Generating Chapter {chapter_number} for: {title}", file=sys.stderr)
        print(f"Using context from {len(previous_chapters)} previous chapters", file=sys.stderr)

    # Create generator
    generator = StoryGenerator(
        api_key=api_key,
        model=model,
        on_progress=progress_callback if verbose else None
    )

    # Generate chapter
    try:
        chapter = await generator.generate_chapter(
            title=title,
            premise=premise,
            genre=genre,
            characters=characters,
            locations=locations,
            chapter_number=chapter_number,
            previous_chapters=previous_chapters
        )
    except Exception as e:
        return {"success": False, "error": str(e)}

    # Convert to dict and add to webtoon
    chapter_dict = chapter.model_dump()
    data['chapters'].append(chapter_dict)

    # Sort chapters by number
    data['chapters'].sort(key=lambda x: x['number'])

    # Save updated webtoon
    webtoon_path.write_text(json.dumps(data, indent=2, default=str))

    total_segments = sum(len(s['segments']) for s in chapter_dict['scenes'])

    return {
        "success": True,
        "chapter_number": chapter_number,
        "title": chapter.title,
        "synopsis": chapter.synopsis,
        "num_scenes": len(chapter.scenes),
        "num_segments": total_segments,
        "path": str(webtoon_path)
    }


async def main_async(args):
    """Async main function."""
    api_key = args.api_key or os.getenv("GEMINI_API_KEY")

    if not api_key:
        print(json.dumps({
            "success": False,
            "error": "API key required. Provide --api-key or set GEMINI_API_KEY in .env"
        }, indent=2), file=sys.stderr)
        sys.exit(1)

    webtoon_path = Path(args.webtoon)

    result = await add_chapter(
        webtoon_path=webtoon_path,
        chapter_number=args.chapter,
        api_key=api_key,
        model=args.model,
        verbose=args.verbose
    )

    if result["success"]:
        print(f"\nSuccess! Chapter {result['chapter_number']} added:", file=sys.stderr)
        print(f"  Title: {result['title']}", file=sys.stderr)
        print(f"  Scenes: {result['num_scenes']}", file=sys.stderr)
        print(f"  Segments: {result['num_segments']}", file=sys.stderr)
        print(f"  Saved to: {result['path']}", file=sys.stderr)

        # Output JSON for piping
        print(json.dumps(result))
    else:
        print(json.dumps(result, indent=2), file=sys.stderr)
        sys.exit(1)


def main():
    load_env()

    parser = argparse.ArgumentParser(
        description="Add a new chapter to an existing webtoon",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Add next chapter (auto-increment)
  python skills/story-generator/add_chapter.py webtoons/my_webtoon/webtoon.json

  # Add specific chapter number
  python skills/story-generator/add_chapter.py webtoons/my_webtoon/webtoon.json --chapter 5

  # With verbose output
  python skills/story-generator/add_chapter.py webtoons/my_webtoon/webtoon.json --verbose
        """
    )
    parser.add_argument("webtoon", help="Path to webtoon.json")
    parser.add_argument("--chapter", type=int, help="Chapter number (defaults to next chapter)")
    parser.add_argument("--api-key", help="Gemini API key (defaults to GEMINI_API_KEY from .env)")
    parser.add_argument("--model", default="gemini-2.5-pro-preview-06-05",
                        help="Gemini model to use (default: gemini-2.5-pro-preview-06-05)")
    parser.add_argument("--verbose", "-v", action="store_true", help="Enable verbose output")

    args = parser.parse_args()

    asyncio.run(main_async(args))


if __name__ == "__main__":
    main()
