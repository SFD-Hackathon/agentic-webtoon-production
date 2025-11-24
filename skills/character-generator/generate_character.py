#!/usr/bin/env python3
"""
Character portrait generation script using Nano Banana API.
Generates consistent character portraits for webtoon production.

This is a thin CLI wrapper around the capabilities.character_generator module.
"""

import json
import argparse
import sys
import os
from pathlib import Path
from dotenv import load_dotenv

# Add project root to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from capabilities.character_generator import generate_character, CharacterGenerationResult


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

    parser = argparse.ArgumentParser(description="Generate webtoon character portraits")
    parser.add_argument("--name", required=True, help="Character name")
    parser.add_argument("--visual-traits", required=True, help="Detailed visual description")
    parser.add_argument("--character-id", help="Character ID for output filename")

    # Style options
    parser.add_argument("--art-style", default="manhwa", help="Art style: manhwa, manga, anime, etc.")
    parser.add_argument("--color-palette", default="vibrant", help="Color palette")
    parser.add_argument("--pose", default="reference_sheet", help="Pose: portrait, full_body, bust, profile, three_quarter")
    parser.add_argument("--expression", default="neutral", help="Expression: neutral, happy, sad, etc.")
    parser.add_argument("--background", default="pure white", help="Background description")

    # API options
    parser.add_argument("--api-key", help="Nano Banana API key")
    parser.add_argument("--api-base", help="API base URL")
    parser.add_argument("--model", default="hard", help="Model: easy or hard (default: hard for quality)")

    # Output
    parser.add_argument("--output-dir", default="assets/characters", help="Output directory")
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
    result: CharacterGenerationResult = generate_character(
        name=args.name,
        visual_traits=args.visual_traits,
        character_id=args.character_id,
        art_style=args.art_style,
        color_palette=args.color_palette,
        pose=args.pose,
        expression=args.expression,
        background=args.background,
        model=args.model,
        output_dir=args.output_dir,
        api_key=api_key,
        api_base=api_base,
        save_metadata=True,
        on_progress=progress_callback if args.verbose else None
    )

    if result.success:
        if args.verbose:
            print(f"Saved to: {result.output_path}", file=sys.stderr)

        # Output JSON for piping (compatible with existing format)
        output = {
            "success": True,
            "character_id": result.character_id,
            "character_name": result.character_name,
            "timestamp": result.timestamp,
            "input": result.input_params,
            "prompt": result.prompt,
            "output": {
                "output_path": result.output_path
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
