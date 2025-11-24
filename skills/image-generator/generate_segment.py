#!/usr/bin/env python3
"""
Segment image generation script using Nano Banana API.
Generates webtoon segment images from visual descriptions.

This is a thin CLI wrapper around the capabilities.image_generator module.
"""

import json
import argparse
import sys
import os
from pathlib import Path
from dotenv import load_dotenv

# Add project root to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from capabilities.image_generator import generate_segment, ImageGenerationResult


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

    parser = argparse.ArgumentParser(description="Generate webtoon segment images")
    parser.add_argument("--description", required=True, help="Visual description of the segment")
    parser.add_argument("--segment-id", help="Segment ID for naming output file")

    # Style options
    parser.add_argument("--art-style", default="manhwa", help="Art style: manhwa, manga, anime, etc.")
    parser.add_argument("--color-palette", default="vibrant", help="Color palette: vibrant, muted, pastel, etc.")
    parser.add_argument("--shot-type", default="medium", help="Shot type: close_up, medium, wide, etc.")
    parser.add_argument("--mood", default="neutral", help="Mood: neutral, happy, tense, etc.")
    parser.add_argument("--height-hint", default="standard", help="Height: short, standard, tall, dramatic")
    parser.add_argument("--canvas-width", type=int, default=800, help="Canvas width in pixels")

    # Characters
    parser.add_argument("--characters", nargs="*", help="Character descriptions")

    # Reference images
    parser.add_argument("--reference-images", nargs="*", help="Reference image URLs or paths")

    # API options
    parser.add_argument("--api-key", help="Nano Banana API key (defaults to NANO_BANANA_API_KEY)")
    parser.add_argument("--api-base", help="API base URL (defaults to NANO_BANANA_API_BASE)")
    parser.add_argument("--model", default="easy", help="Model: easy (fast) or hard (quality)")

    # Output
    parser.add_argument("--output-dir", default="assets/chapters", help="Output directory")
    parser.add_argument("--output", help="Specific output file path")

    parser.add_argument("--no-canvas", action="store_true", help="Disable canvas template reference")
    parser.add_argument("--scene-continuity", action="store_true", help="Enable scene continuity mode (prioritize consistency with previous scene images)")
    parser.add_argument("--reference-guide", help="Detailed description of each reference image for the prompt")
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
    result: ImageGenerationResult = generate_segment(
        description=args.description,
        segment_id=args.segment_id or "segment",
        art_style=args.art_style,
        color_palette=args.color_palette,
        shot_type=args.shot_type,
        mood=args.mood,
        height_hint=args.height_hint,
        canvas_width=args.canvas_width,
        characters=args.characters,
        reference_images=args.reference_images,
        model=args.model,
        output_dir=args.output_dir,
        api_key=api_key,
        api_base=api_base,
        save_metadata=True,
        on_progress=progress_callback if args.verbose else None,
        has_scene_continuity=args.scene_continuity,
        reference_guide=args.reference_guide
    )

    if result.success:
        if args.verbose:
            print(f"Raw saved to: {result.raw_path}", file=sys.stderr)
            print(f"Processed saved to: {result.output_path}", file=sys.stderr)

        # Output JSON for piping (compatible with existing format)
        output = {
            "success": True,
            "segment_id": result.segment_id,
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
