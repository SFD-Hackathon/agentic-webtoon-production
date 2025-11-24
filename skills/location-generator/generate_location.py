#!/usr/bin/env python3
"""
Location reference image generation script using Nano Banana API.
Generates consistent location/background reference images for webtoon production.

This is a thin CLI wrapper around the capabilities.location_generator module.
"""

import json
import argparse
import sys
import os
from pathlib import Path
from dotenv import load_dotenv

# Add project root to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from capabilities.location_generator import generate_location, LocationGenerationResult


def load_env():
    """Load environment variables from .env file."""
    for path in [Path.cwd() / '.env', Path.cwd().parent / '.env', Path.cwd().parent.parent / '.env']:
        if path.exists():
            load_dotenv(path)
            break


def progress_callback(message: str):
    """Print progress messages to stderr."""
    print(message, file=sys.stderr)


def main():
    load_env()

    parser = argparse.ArgumentParser(description="Generate location reference images for webtoon production")
    parser.add_argument("--name", required=True, help="Location name")
    parser.add_argument("--description", required=True, help="Detailed location description")
    parser.add_argument("--location-id", required=True, help="Location ID for naming output file")

    # Style options
    parser.add_argument("--art-style", default="manhwa", help="Art style: manhwa, manga, anime, etc.")
    parser.add_argument("--color-palette", default="vibrant", help="Color palette: vibrant, muted, pastel, etc.")
    parser.add_argument("--time-of-day", default="day", help="Time: dawn, day, afternoon, dusk, night, overcast")
    parser.add_argument("--mood", default="neutral", help="Mood: neutral, cozy, tense, mysterious, etc.")
    parser.add_argument("--view-type", default="wide", help="View: wide, medium, detail, panoramic")

    # Reference images
    parser.add_argument("--reference-images", nargs="*", help="Reference image URLs or paths")

    # API options
    parser.add_argument("--api-key", help="Nano Banana API key (defaults to NANO_BANANA_API_KEY)")
    parser.add_argument("--api-base", help="API base URL (defaults to NANO_BANANA_API_BASE)")
    parser.add_argument("--model", default="hard", help="Model: easy (fast) or hard (quality)")

    # Output
    parser.add_argument("--output-dir", default="assets/locations", help="Output directory")
    parser.add_argument("--output", help="Specific output file path")
    parser.add_argument("--verbose", action="store_true", help="Enable verbose output")

    args = parser.parse_args()

    api_key = args.api_key or os.getenv("NANO_BANANA_API_KEY")
    api_base = args.api_base or os.getenv("NANO_BANANA_API_BASE")

    if not api_key:
        print(json.dumps({
            "success": False,
            "error": "API key required. Provide --api-key or set NANO_BANANA_API_KEY in .env"
        }, indent=2), file=sys.stderr)
        sys.exit(1)

    # Use the capability layer
    result: LocationGenerationResult = generate_location(
        name=args.name,
        description=args.description,
        location_id=args.location_id,
        art_style=args.art_style,
        color_palette=args.color_palette,
        time_of_day=args.time_of_day,
        mood=args.mood,
        view_type=args.view_type,
        model=args.model,
        output_dir=args.output_dir,
        reference_images=args.reference_images,
        api_key=api_key,
        api_base=api_base,
        save_metadata=True,
        on_progress=progress_callback if args.verbose else None
    )

    if result.success:
        if args.verbose:
            print(f"Raw saved to: {result.raw_path}", file=sys.stderr)
            print(f"Processed saved to: {result.output_path}", file=sys.stderr)

        # Output JSON for piping (compatible with existing format)
        output = {
            "success": True,
            "location_id": result.location_id,
            "timestamp": result.timestamp,
            "input": result.input_params,
            "prompt": result.prompt,
            "output": {
                "output_path": result.output_path,
                "raw_path": result.raw_path,
                "dimensions": result.dimensions
            },
            "api_response": {
                "model_used": result.model_used,
                "usage": result.usage
            }
        }
        print(json.dumps(output, indent=2))
    else:
        print(json.dumps({
            "success": False,
            "error": result.error
        }, indent=2), file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
