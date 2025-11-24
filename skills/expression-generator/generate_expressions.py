#!/usr/bin/env python3
"""
Expression sheet generation script using Nano Banana API.
Generates multiple expressions for a character in a single sheet or individual images.
"""

import json
import base64
import argparse
import sys
import os
from pathlib import Path
from typing import Optional, List
import requests
from dotenv import load_dotenv

# API Configuration
DEFAULT_API_BASE = "https://ai.t8star.cn"
DEFAULT_MODEL = "gemini-2.5-flash-image"
COMPLEX_MODEL = "gemini-3-pro-image-preview"

# Standard expression set for webtoons
STANDARD_EXPRESSIONS = [
    "neutral",
    "happy",
    "sad",
    "angry",
    "surprised",
    "embarrassed",
    "worried",
    "determined"
]


def map_complexity_to_model(complexity: str) -> str:
    """Map complexity level to actual model name."""
    if complexity.lower() == "easy":
        return DEFAULT_MODEL
    elif complexity.lower() == "hard":
        return COMPLEX_MODEL
    return complexity


def build_expression_sheet_prompt(
    name: str,
    visual_traits: str,
    expressions: List[str],
    art_style: str = "manhwa"
) -> str:
    """Build prompt for expression sheet (multiple expressions in one image)."""

    expressions_text = ", ".join(expressions)

    prompt_parts = [
        f"Character expression sheet for webtoon",
        f"{art_style} art style",
        f"Character: {name}",
        f"Visual traits: {visual_traits}",
        f"Grid layout showing {len(expressions)} different expressions",
        f"Expressions to show: {expressions_text}",
        "Each expression clearly labeled or distinct",
        "Consistent character design across all expressions",
        "Head and shoulders view for each expression",
        "Clean white or simple background",
        "Professional character sheet format",
        "No watermarks"
    ]

    return ". ".join(prompt_parts)


def build_single_expression_prompt(
    name: str,
    visual_traits: str,
    expression: str,
    art_style: str = "manhwa"
) -> str:
    """Build prompt for single expression portrait."""

    prompt_parts = [
        f"Character portrait for webtoon",
        f"{art_style} art style",
        f"Character: {name}",
        f"Visual traits: {visual_traits}",
        f"Expression: {expression}",
        "Head and shoulders portrait",
        "Clean simple background",
        "Consistent with character design sheet style",
        "Professional webtoon art quality",
        "No text or watermarks"
    ]

    return ". ".join(prompt_parts)


def call_image_generation_api(
    prompt: str,
    api_key: str,
    api_base: str,
    model: str = "hard"
) -> dict:
    """Call the image generation API."""
    model = map_complexity_to_model(model)
    api_endpoint = f"{api_base.rstrip('/')}/v1/chat/completions"

    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Authorization": f"Bearer {api_key}"
    }

    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False
    }

    try:
        response = requests.post(api_endpoint, json=payload, headers=headers, timeout=120)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        raise Exception(f"API request failed: {str(e)}")


def extract_image_from_response(response: dict) -> Optional[str]:
    """Extract image content from API response."""
    try:
        if "choices" not in response or len(response["choices"]) == 0:
            return None
        message = response["choices"][0].get("message", {})
        return message.get("content", "")
    except (KeyError, IndexError, TypeError):
        return None


def save_image_from_base64(base64_data: str, output_path: str) -> str:
    """Save base64 image data to file."""
    if base64_data.startswith("data:"):
        base64_data = base64_data.split(",", 1)[1]

    image_data = base64.b64decode(base64_data)
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, "wb") as f:
        f.write(image_data)

    return output_path


def load_env():
    """Load environment variables from .env file."""
    for path in [Path.cwd() / '.env', Path.cwd().parent / '.env', Path.cwd().parent.parent / '.env']:
        if path.exists():
            load_dotenv(path)
            break


def main():
    load_env()

    parser = argparse.ArgumentParser(description="Generate character expression sheets")
    parser.add_argument("--name", required=True, help="Character name")
    parser.add_argument("--visual-traits", required=True, help="Detailed visual description")
    parser.add_argument("--character-id", help="Character ID for output filename")

    # Expression options
    parser.add_argument("--expressions", nargs="*", help="List of expressions (default: standard set)")
    parser.add_argument("--mode", default="sheet", choices=["sheet", "individual"],
                        help="Generate one sheet or individual images")

    # Style options
    parser.add_argument("--art-style", default="manhwa", help="Art style")

    # API options
    parser.add_argument("--api-key", help="Nano Banana API key")
    parser.add_argument("--api-base", help="API base URL")
    parser.add_argument("--model", default="hard", help="Model: easy or hard")

    # Output
    parser.add_argument("--output-dir", default="assets/characters", help="Output directory")

    parser.add_argument("--verbose", action="store_true", help="Enable verbose output")

    args = parser.parse_args()

    api_key = args.api_key or os.getenv("NANO_BANANA_API_KEY")
    api_base = args.api_base or os.getenv("NANO_BANANA_API_BASE", DEFAULT_API_BASE)

    if not api_key:
        print(json.dumps({
            "success": False,
            "error": "API key required. Provide --api-key or set NANO_BANANA_API_KEY in .env"
        }, indent=2), file=sys.stderr)
        sys.exit(1)

    expressions = args.expressions or STANDARD_EXPRESSIONS
    char_id = args.character_id or args.name.lower().replace(" ", "_")
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    results = []

    try:
        if args.mode == "sheet":
            # Generate single sheet with all expressions
            prompt = build_expression_sheet_prompt(
                name=args.name,
                visual_traits=args.visual_traits,
                expressions=expressions,
                art_style=args.art_style
            )

            if args.verbose:
                print(f"Generating expression sheet...", file=sys.stderr)
                print(f"Prompt: {prompt}", file=sys.stderr)

            response = call_image_generation_api(
                prompt=prompt,
                api_key=api_key,
                api_base=api_base,
                model=args.model
            )

            image_content = extract_image_from_response(response)
            if not image_content:
                raise Exception("No image content in response")

            output_path = str(output_dir / f"{char_id}_expressions.png")

            if image_content.startswith("data:") or len(image_content) > 500:
                saved_path = save_image_from_base64(image_content, output_path)
                results.append({
                    "type": "sheet",
                    "expressions": expressions,
                    "output_path": saved_path
                })
            else:
                results.append({
                    "type": "sheet",
                    "expressions": expressions,
                    "image_url": image_content
                })

        else:
            # Generate individual expression images
            for expression in expressions:
                prompt = build_single_expression_prompt(
                    name=args.name,
                    visual_traits=args.visual_traits,
                    expression=expression,
                    art_style=args.art_style
                )

                if args.verbose:
                    print(f"Generating {expression} expression...", file=sys.stderr)

                response = call_image_generation_api(
                    prompt=prompt,
                    api_key=api_key,
                    api_base=api_base,
                    model=args.model
                )

                image_content = extract_image_from_response(response)
                if not image_content:
                    print(f"Warning: No image for {expression}", file=sys.stderr)
                    continue

                output_path = str(output_dir / f"{char_id}_{expression}.png")

                if image_content.startswith("data:") or len(image_content) > 500:
                    saved_path = save_image_from_base64(image_content, output_path)
                    results.append({
                        "expression": expression,
                        "output_path": saved_path
                    })
                else:
                    results.append({
                        "expression": expression,
                        "image_url": image_content
                    })

        print(json.dumps({
            "success": True,
            "character_id": char_id,
            "character_name": args.name,
            "mode": args.mode,
            "results": results
        }, indent=2))

    except Exception as e:
        print(json.dumps({
            "success": False,
            "error": str(e)
        }, indent=2), file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
