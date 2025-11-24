#!/usr/bin/env python3
"""
Generate N chapters sequentially for a webtoon, including story and images.

This script can either:
1. Bootstrap a new webtoon from scratch (with --new)
2. Add chapters to an existing webtoon

Usage:
    # Bootstrap a new webtoon with 3 chapters
    python scripts/generate_webtoon.py --new --title "My Story" --premise "A hero's journey" --chapters 3

    # Add chapters to existing webtoon
    python scripts/generate_webtoon.py webtoons/my_webtoon/webtoon.json --next-chapters 3
    python scripts/generate_webtoon.py webtoons/my_webtoon/webtoon.json --next-chapters 5 --start 4
    python scripts/generate_webtoon.py webtoons/my_webtoon/webtoon.json --next-chapters 2 --story-only
    python scripts/generate_webtoon.py webtoons/my_webtoon/webtoon.json --next-chapters 2 --images-only
"""

import json
import argparse
import sys
import os
import time
import asyncio
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv

# Add project root to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from capabilities.story_generator import StoryGenerator, GenCharacter, GenLocation, generate_webtoon, StoryGenerationResult
from capabilities.image_generator import generate_chapter, ImageGenerationResult, ChapterGenerationResult
from capabilities.character_generator import generate_character, stylize_character_from_photo


def load_env():
    """Load environment variables from .env file."""
    env_path = Path.cwd() / '.env'
    if env_path.exists():
        load_dotenv(env_path)
    else:
        parent_env = Path.cwd().parent / '.env'
        if parent_env.exists():
            load_dotenv(parent_env)


def log(message: str, level: str = "INFO"):
    """Print timestamped log message."""
    timestamp = datetime.now().strftime("%H:%M:%S")
    print(f"[{timestamp}] [{level}] {message}")


def progress_callback(message: str):
    """Print story generation progress."""
    log(message, "STORY")


def image_progress_callback(current: int, total: int, message: str):
    """Print image generation progress."""
    log(f"[{current}/{total}] {message}", "IMAGE")


def segment_complete_callback(result: ImageGenerationResult):
    """Print result after each segment."""
    if result.success:
        log(f"  Success: {result.segment_id}", "IMAGE")
    else:
        log(f"  Failed: {result.segment_id} - {result.error}", "ERROR")


def parse_characters(characters_file: str = None, character_args: list = None) -> list:
    """
    Parse character definitions from file or command line arguments.

    Args:
        characters_file: Path to JSON file with character definitions
        character_args: List of "Name" or "Name:/path/to/image.jpg" strings

    Returns:
        List of GenCharacter objects
    """
    characters = []

    # Load from JSON file
    if characters_file:
        char_path = Path(characters_file)
        if not char_path.exists():
            print(f"Error: Characters file not found: {characters_file}")
            sys.exit(1)

        try:
            char_data = json.loads(char_path.read_text())
            if not isinstance(char_data, list):
                char_data = [char_data]

            for c in char_data:
                # Generate ID from name if not provided
                char_id = c.get('id') or c['name'].lower().replace(' ', '_').replace('-', '_')
                char_id = ''.join(ch for ch in char_id if ch.isalnum() or ch == '_')

                # Parse name parts
                name_parts = c['name'].split()
                first_name = name_parts[0] if name_parts else c['name']
                last_name = name_parts[-1] if len(name_parts) > 1 else None

                characters.append(GenCharacter(
                    id=char_id,
                    name=c['name'],
                    first_name=c.get('first_name', first_name),
                    last_name=c.get('last_name', last_name),
                    nickname=c.get('nickname'),
                    description=c.get('description', f"A character named {c['name']}"),
                    visual_traits=c.get('visual_traits', ''),
                    age=c.get('age'),
                    main=c.get('main', True),  # Default to main for user-provided
                    reference_image=c.get('reference_image'),
                    user_provided=True
                ))
        except (json.JSONDecodeError, KeyError) as e:
            print(f"Error parsing characters file: {e}")
            sys.exit(1)

    # Parse inline character arguments
    if character_args:
        for char_arg in character_args:
            if ':' in char_arg:
                # Format: "Name:/path/to/image.jpg"
                name, image_path = char_arg.rsplit(':', 1)
                # Handle Windows paths that contain colons (e.g., C:\path)
                if len(name) == 1 and name.isalpha():
                    # This was a drive letter, re-join
                    name = char_arg.rsplit(':', 1)[0]
                    parts = char_arg.split(':')
                    if len(parts) >= 3:
                        name = parts[0]
                        image_path = ':'.join(parts[1:])
            else:
                name = char_arg
                image_path = None

            # Generate ID from name
            char_id = name.lower().replace(' ', '_').replace('-', '_')
            char_id = ''.join(ch for ch in char_id if ch.isalnum() or ch == '_')

            # Parse name parts
            name_parts = name.split()
            first_name = name_parts[0] if name_parts else name
            last_name = name_parts[-1] if len(name_parts) > 1 else None

            characters.append(GenCharacter(
                id=char_id,
                name=name,
                first_name=first_name,
                last_name=last_name,
                description=f"A character named {name}",
                visual_traits='',  # Will be inferred from image if provided
                main=True,  # Default to main for user-provided
                reference_image=image_path,
                user_provided=True
            ))

    return characters


async def bootstrap_webtoon(
    title: str,
    premise: str,
    genre: str = "fantasy romance",
    num_chapters: int = 1,
    webtoon_id: str = None,
    output_dir: str = None,
    story_model: str = "gemini-2.5-pro-preview-06-05",
    verbose: bool = True,
    provided_characters: list = None
) -> dict:
    """
    Bootstrap a new webtoon from scratch.

    Args:
        title: Webtoon title
        premise: Story premise/logline
        genre: Genre (default: fantasy romance)
        num_chapters: Number of initial chapters to generate
        webtoon_id: Webtoon ID (defaults to snake_case of title)
        output_dir: Output directory (defaults to webtoons/{webtoon_id})
        story_model: Model for story generation
        verbose: Enable verbose output
        provided_characters: Optional list of GenCharacter objects with names/reference images

    Returns:
        Result dict with webtoon path and stats
    """
    # Generate webtoon ID from title if not provided
    if not webtoon_id:
        webtoon_id = title.lower().replace(" ", "_").replace("-", "_")
        # Remove special characters
        webtoon_id = "".join(c for c in webtoon_id if c.isalnum() or c == "_")

    # Determine output path
    if output_dir:
        output_path = Path(output_dir) / "webtoon.json"
    else:
        output_path = Path(f"webtoons/{webtoon_id}/webtoon.json")

    # Create directory structure
    output_path.parent.mkdir(parents=True, exist_ok=True)
    (output_path.parent / "assets" / "characters").mkdir(parents=True, exist_ok=True)
    (output_path.parent / "assets" / "chapters").mkdir(parents=True, exist_ok=True)
    (output_path.parent / "assets" / "covers").mkdir(parents=True, exist_ok=True)
    (output_path.parent / "assets" / "locations").mkdir(parents=True, exist_ok=True)

    if verbose:
        log(f"Bootstrapping new webtoon: {title}")
        log(f"ID: {webtoon_id}")
        log(f"Premise: {premise}")
        log(f"Genre: {genre}")
        log(f"Initial chapters: {num_chapters}")
        if provided_characters:
            log(f"User-provided characters: {len(provided_characters)}")
            for c in provided_characters:
                ref_info = f" (ref: {c.reference_image})" if c.reference_image else ""
                log(f"  - {c.name}{ref_info}")
        log(f"Output: {output_path}")

    # Use the story generator capability to create full webtoon
    result: StoryGenerationResult = await generate_webtoon(
        title=title,
        premise=premise,
        genre=genre,
        num_chapters=num_chapters,
        output_path=str(output_path),
        model=story_model,
        on_progress=progress_callback if verbose else None,
        provided_characters=provided_characters
    )

    if not result.success:
        return {"success": False, "error": result.error}

    # Update ID in saved file if needed
    if result.webtoon_data.get("id") != webtoon_id:
        result.webtoon_data["id"] = webtoon_id
        output_path.write_text(json.dumps(result.webtoon_data, indent=2, default=str))

    # Generate stylized character sheets for user-provided characters with reference images
    stylized_count = 0
    if provided_characters:
        characters_with_refs = [c for c in provided_characters if c.reference_image]
        if characters_with_refs and verbose:
            log(f"Generating stylized character sheets for {len(characters_with_refs)} character(s)...")

        # Get webtoon style from result
        webtoon_data = result.webtoon_data
        style = webtoon_data.get("style", {})
        art_style = style.get("art_style", "manhwa")
        color_palette = style.get("color_palette", "vibrant")

        character_output_dir = output_path.parent / "assets" / "characters"

        for char in characters_with_refs:
            if verbose:
                log(f"  Stylizing {char.name} from {char.reference_image}")

            try:
                char_result = stylize_character_from_photo(
                    name=char.name,
                    reference_image=char.reference_image,
                    character_id=char.id,
                    art_style=art_style,
                    color_palette=color_palette,
                    pose="reference_sheet",
                    background="pure white",
                    model="hard",
                    output_dir=str(character_output_dir),
                    save_metadata=True,
                    on_progress=progress_callback if verbose else None
                )

                if char_result.success:
                    stylized_count += 1
                    if verbose:
                        log(f"    Saved: {char_result.output_path}")

                    # Update character URL in webtoon data
                    webtoon_data = json.loads(output_path.read_text())
                    for c in webtoon_data.get("characters", []):
                        if c["id"] == char.id:
                            # Use relative path for portability
                            c["url"] = f"assets/characters/{char.id}.png"
                            break
                    output_path.write_text(json.dumps(webtoon_data, indent=2, default=str))
                else:
                    if verbose:
                        log(f"    Failed: {char_result.error}", "WARN")
            except Exception as e:
                if verbose:
                    log(f"    Error stylizing {char.name}: {e}", "ERROR")

        if verbose and characters_with_refs:
            log(f"Stylized {stylized_count}/{len(characters_with_refs)} character(s)")

    return {
        "success": True,
        "webtoon_path": str(output_path),
        "webtoon_id": webtoon_id,
        "title": title,
        "num_characters": result.num_characters,
        "num_locations": result.num_locations,
        "num_chapters": result.num_chapters,
        "num_scenes": result.num_scenes,
        "num_segments": result.num_segments,
        "stylized_characters": stylized_count
    }


async def generate_story_chapter(
    webtoon_path: Path,
    chapter_number: int,
    model: str = "gemini-2.5-pro-preview-06-05",
    verbose: bool = True
) -> dict:
    """
    Generate story for a single chapter.

    Returns:
        Result dict with success status and chapter info
    """
    data = json.loads(webtoon_path.read_text())

    title = data['title']
    premise = data['premise']
    genre = data.get('genre', 'fantasy romance')

    # Check if chapter already exists
    existing_chapters = data.get('chapters', [])
    for ch in existing_chapters:
        if ch['number'] == chapter_number:
            return {"success": False, "error": f"Chapter {chapter_number} already exists", "skipped": True}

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
        log(f"Generating story for Chapter {chapter_number}: {title}")
        log(f"Using context from {len(previous_chapters)} previous chapters")

    # Create generator
    generator = StoryGenerator(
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

    # Reload data in case it changed
    data = json.loads(webtoon_path.read_text())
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
        "num_segments": total_segments
    }


def generate_images_for_chapter(
    webtoon_path: Path,
    chapter_number: int,
    model: str = "hard",
    verbose: bool = True,
    retry_failed: bool = True,
    max_retries: int = 3
) -> ChapterGenerationResult:
    """
    Generate images for a chapter with retry logic.
    """
    result = generate_chapter(
        webtoon_path=str(webtoon_path),
        chapter_number=chapter_number,
        model=model,
        on_progress=image_progress_callback if verbose else None,
        on_segment_complete=segment_complete_callback if verbose else None
    )

    # Retry failed segments
    if retry_failed and result.failed_segments > 0:
        log(f"Retrying {result.failed_segments} failed segments...", "RETRY")

        from capabilities.image_generator import generate_segment

        webtoon = json.loads(webtoon_path.read_text())
        style = webtoon.get("style", {})
        art_style = style.get("art_style", "manhwa")
        color_palette = style.get("color_palette", "vibrant")

        # Build character lookup
        char_lookup = {}
        for c in webtoon.get("characters", []):
            char_lookup[c["id"]] = c.get("visual_traits", c.get("description", ""))

        # Find the chapter
        chapter = None
        for ch in webtoon["chapters"]:
            if ch["number"] == chapter_number:
                chapter = ch
                break

        if chapter:
            output_dir = str(webtoon_path.parent / "assets" / "chapters" / f"ch{chapter_number}")

            # Find failed segments by checking which files don't exist
            for scene in chapter["scenes"]:
                for segment in scene["segments"]:
                    seg_id = segment["id"]

                    # Check if image exists
                    img_path = Path(output_dir) / f"{seg_id}.jpg"
                    if img_path.exists():
                        continue

                    # Retry this segment
                    for retry in range(max_retries):
                        log(f"Retry {retry + 1}/{max_retries} for {seg_id}", "RETRY")

                        char_descs = []
                        for char_id in segment.get("characters", []):
                            if char_id in char_lookup:
                                char_descs.append(char_lookup[char_id])

                        retry_result = generate_segment(
                            description=segment["description"],
                            segment_id=seg_id,
                            art_style=art_style,
                            color_palette=color_palette,
                            shot_type=segment.get("shot_type", "medium"),
                            mood=segment.get("mood", "neutral"),
                            height_hint=segment.get("height_hint", "standard"),
                            characters=char_descs if char_descs else None,
                            model=model,
                            output_dir=output_dir
                        )

                        if retry_result.success:
                            log(f"  Success on retry: {seg_id}", "RETRY")
                            result.successful_segments += 1
                            result.failed_segments -= 1
                            break
                        else:
                            log(f"  Failed: {retry_result.error}", "ERROR")
                            time.sleep(2)  # Brief pause before retry

    return result


async def generate_chapters(
    webtoon_path: Path,
    num_chapters: int,
    start_chapter: int = None,
    story_model: str = "gemini-2.5-pro-preview-06-05",
    image_model: str = "hard",
    story_only: bool = False,
    images_only: bool = False,
    verbose: bool = True
) -> dict:
    """
    Generate N chapters sequentially.

    Args:
        webtoon_path: Path to webtoon.json
        num_chapters: Number of chapters to generate
        start_chapter: Starting chapter number (defaults to next chapter)
        story_model: Model for story generation
        image_model: Model for image generation (easy or hard)
        story_only: Only generate stories, skip images
        images_only: Only generate images for existing chapters
        verbose: Enable verbose output

    Returns:
        Summary dict with results
    """
    if not webtoon_path.exists():
        return {"success": False, "error": f"Webtoon not found: {webtoon_path}"}

    data = json.loads(webtoon_path.read_text())
    existing_chapters = len(data.get('chapters', []))

    if start_chapter is None:
        start_chapter = existing_chapters + 1

    log(f"Starting generation of {num_chapters} chapters")
    log(f"Webtoon: {data['title']}")
    log(f"Existing chapters: {existing_chapters}")
    log(f"Starting from chapter: {start_chapter}")
    log(f"Story model: {story_model}")
    log(f"Image model: {image_model}")
    print("=" * 60)

    results = {
        "webtoon": data['title'],
        "chapters_requested": num_chapters,
        "start_chapter": start_chapter,
        "chapters": [],
        "total_segments_generated": 0,
        "total_segments_failed": 0,
        "started_at": datetime.now().isoformat()
    }

    start_time = time.time()

    for i in range(num_chapters):
        chapter_num = start_chapter + i
        chapter_result = {
            "number": chapter_num,
            "story": None,
            "images": None
        }

        print()
        log(f"{'='*20} CHAPTER {chapter_num} {'='*20}")

        # Generate story
        if not images_only:
            log(f"Generating story for Chapter {chapter_num}...")
            story_result = await generate_story_chapter(
                webtoon_path=webtoon_path,
                chapter_number=chapter_num,
                model=story_model,
                verbose=verbose
            )

            chapter_result["story"] = story_result

            if story_result.get("skipped"):
                log(f"Chapter {chapter_num} already exists, skipping story generation", "SKIP")
            elif story_result["success"]:
                log(f"Story complete: {story_result['title']}")
                log(f"  Scenes: {story_result['num_scenes']}, Segments: {story_result['num_segments']}")
            else:
                log(f"Story generation failed: {story_result['error']}", "ERROR")
                results["chapters"].append(chapter_result)
                continue  # Skip image generation if story failed

        # Generate images
        if not story_only:
            # Reload to get latest chapter data
            data = json.loads(webtoon_path.read_text())

            # Check if chapter exists
            chapter_exists = any(ch['number'] == chapter_num for ch in data.get('chapters', []))

            if not chapter_exists:
                log(f"Chapter {chapter_num} doesn't exist, skipping image generation", "SKIP")
            else:
                log(f"Generating images for Chapter {chapter_num}...")
                image_result = generate_images_for_chapter(
                    webtoon_path=webtoon_path,
                    chapter_number=chapter_num,
                    model=image_model,
                    verbose=verbose
                )

                chapter_result["images"] = {
                    "success": image_result.success,
                    "total": image_result.total_segments,
                    "successful": image_result.successful_segments,
                    "failed": image_result.failed_segments,
                    "duration": image_result.duration_seconds
                }

                results["total_segments_generated"] += image_result.successful_segments
                results["total_segments_failed"] += image_result.failed_segments

                log(f"Images complete: {image_result.successful_segments}/{image_result.total_segments}")
                if image_result.failed_segments > 0:
                    log(f"  Failed: {image_result.failed_segments} segments", "WARN")

        results["chapters"].append(chapter_result)

    # Summary
    total_time = time.time() - start_time
    results["duration_seconds"] = total_time
    results["completed_at"] = datetime.now().isoformat()

    print()
    print("=" * 60)
    log("GENERATION COMPLETE")
    log(f"Chapters processed: {len(results['chapters'])}")
    log(f"Total segments generated: {results['total_segments_generated']}")
    if results['total_segments_failed'] > 0:
        log(f"Total segments failed: {results['total_segments_failed']}", "WARN")
    log(f"Total time: {total_time/60:.1f} minutes")
    print("=" * 60)

    return results


def main():
    load_env()

    parser = argparse.ArgumentParser(
        description="Generate chapters for a webtoon (new or existing)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Bootstrap a new webtoon with 3 chapters (story + images)
  python scripts/generate_webtoon.py --new --title "My Story" --premise "A hero's journey" --chapters 3

  # Bootstrap with custom ID and genre
  python scripts/generate_webtoon.py --new --title "Epic Tale" --premise "..." --genre "action" --id my_epic --chapters 2

  # Bootstrap story only (no images)
  python scripts/generate_webtoon.py --new --title "My Story" --premise "..." --chapters 3 --story-only

  # Bootstrap with user-provided characters (from JSON file)
  python scripts/generate_webtoon.py --new --title "My Story" --premise "..." --chapters 1 \\
      --characters characters.json

  # Bootstrap with inline character (name:image_path format)
  python scripts/generate_webtoon.py --new --title "My Story" --premise "..." --chapters 1 \\
      --character "Alice:/path/to/alice.jpg" --character "Bob:/path/to/bob.png"

  # Add chapters to existing webtoon
  python scripts/generate_webtoon.py webtoons/my_webtoon/webtoon.json --next-chapters 3

  # Generate chapters 4-6 specifically
  python scripts/generate_webtoon.py webtoons/my_webtoon/webtoon.json --next-chapters 3 --start 4

  # Generate only stories (no images)
  python scripts/generate_webtoon.py webtoons/my_webtoon/webtoon.json --next-chapters 5 --story-only

  # Generate only images for existing chapters
  python scripts/generate_webtoon.py webtoons/my_webtoon/webtoon.json --next-chapters 3 --images-only --start 1

  # Use different models
  python scripts/generate_webtoon.py webtoons/my_webtoon/webtoon.json --next-chapters 2 \\
      --story-model gemini-2.5-flash-preview-05-20 --image-model easy

Character JSON format:
  [
    {
      "name": "Alice Chen",
      "description": "A determined young artist...",
      "visual_traits": "Long black hair, brown eyes...",
      "reference_image": "/path/to/alice.jpg",
      "main": true
    }
  ]
        """
    )

    # Webtoon path (optional if --new is used)
    parser.add_argument("webtoon", nargs="?", help="Path to webtoon.json (not needed with --new)")

    # Bootstrap options
    parser.add_argument("--new", action="store_true",
                        help="Bootstrap a new webtoon from scratch")
    parser.add_argument("--title", help="Webtoon title (required with --new)")
    parser.add_argument("--premise", help="Story premise/logline (required with --new)")
    parser.add_argument("--genre", default="fantasy romance",
                        help="Genre (default: fantasy romance)")
    parser.add_argument("--id", help="Webtoon ID (defaults to snake_case of title)")

    # Character options (for --new mode)
    parser.add_argument("--characters", metavar="JSON_FILE",
                        help="JSON file with character definitions (see format in examples)")
    parser.add_argument("--character", action="append", metavar="NAME:IMAGE",
                        help="Add character with name and optional reference image (can be repeated). "
                             "Format: 'Name' or 'Name:/path/to/image.jpg'")

    # Generation options
    parser.add_argument("--chapters", "-n", type=int,
                        help="Number of initial chapters (used with --new)")
    parser.add_argument("--next-chapters", type=int,
                        help="Number of chapters to add to existing webtoon")
    parser.add_argument("--start", "-s", type=int,
                        help="Starting chapter number (defaults to next chapter)")
    parser.add_argument("--story-model", default="gemini-2.5-pro-preview-06-05",
                        help="Model for story generation")
    parser.add_argument("--image-model", default="hard",
                        choices=["easy", "hard"],
                        help="Model for image generation (default: hard)")
    parser.add_argument("--story-only", action="store_true",
                        help="Only generate stories, skip image generation")
    parser.add_argument("--images-only", action="store_true",
                        help="Only generate images for existing chapters")
    parser.add_argument("--quiet", "-q", action="store_true",
                        help="Reduce output verbosity")
    parser.add_argument("--output-json", "-o",
                        help="Save results to JSON file")

    args = parser.parse_args()

    # Validation
    if args.story_only and args.images_only:
        print("Error: Cannot use both --story-only and --images-only")
        sys.exit(1)

    if args.new:
        if not args.title or not args.premise:
            print("Error: --title and --premise are required with --new")
            sys.exit(1)
        if not args.chapters:
            print("Error: --chapters is required with --new")
            sys.exit(1)
        if args.webtoon:
            print("Warning: webtoon path ignored when using --new")
        if args.images_only:
            print("Error: Cannot use --images-only with --new")
            sys.exit(1)
        if args.next_chapters:
            print("Warning: --next-chapters ignored when using --new (use --chapters instead)")
        num_chapters = args.chapters
    else:
        if not args.webtoon:
            print("Error: webtoon path required (or use --new to bootstrap)")
            sys.exit(1)
        if not args.next_chapters:
            print("Error: --next-chapters is required for existing webtoons")
            sys.exit(1)
        if args.chapters:
            print("Warning: --chapters ignored for existing webtoons (use --next-chapters instead)")
        num_chapters = args.next_chapters

    verbose = not args.quiet

    if args.new:
        # Bootstrap new webtoon
        print("=" * 60)
        log("BOOTSTRAP MODE")
        print("=" * 60)

        # Parse provided characters if any
        provided_characters = parse_characters(args.characters, args.character)
        if provided_characters:
            log(f"Using {len(provided_characters)} user-provided character(s)")

        bootstrap_result = asyncio.run(bootstrap_webtoon(
            title=args.title,
            premise=args.premise,
            genre=args.genre,
            num_chapters=num_chapters,
            webtoon_id=args.id,
            story_model=args.story_model,
            verbose=verbose,
            provided_characters=provided_characters if provided_characters else None
        ))

        if not bootstrap_result["success"]:
            log(f"Bootstrap failed: {bootstrap_result['error']}", "ERROR")
            sys.exit(1)

        log(f"Webtoon created: {bootstrap_result['webtoon_path']}")
        log(f"  Characters: {bootstrap_result['num_characters']}")
        log(f"  Locations: {bootstrap_result['num_locations']}")
        log(f"  Chapters: {bootstrap_result['num_chapters']}")
        log(f"  Segments: {bootstrap_result['num_segments']}")

        webtoon_path = Path(bootstrap_result["webtoon_path"])

        # Generate images if not story-only
        if not args.story_only:
            print()
            log("Generating images for all chapters...")

            results = asyncio.run(generate_chapters(
                webtoon_path=webtoon_path,
                num_chapters=num_chapters,
                start_chapter=1,
                story_model=args.story_model,
                image_model=args.image_model,
                story_only=False,
                images_only=True,  # Stories already generated
                verbose=verbose
            ))

            if args.output_json:
                # Merge bootstrap and generation results
                combined = {**bootstrap_result, **results}
                output_path = Path(args.output_json)
                output_path.write_text(json.dumps(combined, indent=2))
                log(f"Results saved to: {output_path}")

            if results.get("total_segments_failed", 0) > 0:
                sys.exit(1)
        else:
            if args.output_json:
                output_path = Path(args.output_json)
                output_path.write_text(json.dumps(bootstrap_result, indent=2))
                log(f"Results saved to: {output_path}")

    else:
        # Add chapters to existing webtoon
        webtoon_path = Path(args.webtoon)

        results = asyncio.run(generate_chapters(
            webtoon_path=webtoon_path,
            num_chapters=num_chapters,
            start_chapter=args.start,
            story_model=args.story_model,
            image_model=args.image_model,
            story_only=args.story_only,
            images_only=args.images_only,
            verbose=verbose
        ))

        if args.output_json:
            output_path = Path(args.output_json)
            output_path.write_text(json.dumps(results, indent=2))
            log(f"Results saved to: {output_path}")

        # Exit with error code if any failures
        if results.get("total_segments_failed", 0) > 0:
            sys.exit(1)


if __name__ == "__main__":
    main()
