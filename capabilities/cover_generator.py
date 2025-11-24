"""
Cover Image Generation Capability

Generates series covers and chapter covers for webtoons.

Usage:
    from capabilities.cover_generator import generate_series_cover, generate_chapter_cover

    # Generate series cover
    result = generate_series_cover(
        webtoon_path="webtoons/my_webtoon/webtoon.json",
        model="hard"
    )

    # Generate chapter cover
    result = generate_chapter_cover(
        webtoon_path="webtoons/my_webtoon/webtoon.json",
        chapter_number=1,
        model="hard"
    )
"""

import json
import base64
import os
import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any, Callable
from dataclasses import dataclass, field, asdict

import requests
from dotenv import load_dotenv

# Load environment
load_dotenv()

# API Configuration
DEFAULT_API_BASE = "https://ai.t8star.cn"
DEFAULT_MODEL = "gemini-2.5-flash-image"
COMPLEX_MODEL = "gemini-3-pro-image-preview"

# Cover dimensions (vertical poster format)
SERIES_COVER_WIDTH = 800
SERIES_COVER_HEIGHT = 1200
CHAPTER_COVER_WIDTH = 800
CHAPTER_COVER_HEIGHT = 600


@dataclass
class CoverGenerationResult:
    """Result of a cover generation."""
    success: bool
    cover_type: str  # "series" or "chapter"
    timestamp: str = ""
    title: str = ""
    prompt: str = ""
    output_path: str = ""
    dimensions: Dict[str, int] = field(default_factory=dict)
    model_used: str = ""
    error: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _map_model(model: str) -> str:
    """Map easy/hard to actual model name."""
    if model.lower() == "easy":
        return DEFAULT_MODEL
    elif model.lower() == "hard":
        return COMPLEX_MODEL
    return model


def _call_api(
    prompt: str,
    api_key: str,
    api_base: str,
    model: str,
    reference_images: Optional[List[str]] = None
) -> Dict:
    """Call the image generation API."""
    model = _map_model(model)
    api_endpoint = f"{api_base.rstrip('/')}/v1/chat/completions"

    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Authorization": f"Bearer {api_key}"
    }

    content = [{"type": "text", "text": prompt}]

    # Add reference images if provided
    if reference_images:
        for img_path in reference_images:
            if Path(img_path).exists():
                with open(img_path, "rb") as f:
                    img_data = base64.standard_b64encode(f.read()).decode("utf-8")
                ext = Path(img_path).suffix.lower()
                media_type = {
                    ".jpg": "image/jpeg",
                    ".jpeg": "image/jpeg",
                    ".png": "image/png",
                }.get(ext, "image/jpeg")
                content.append({
                    "type": "image_url",
                    "image_url": {"url": f"data:{media_type};base64,{img_data}"}
                })

    payload = {
        "model": model,
        "messages": [{"role": "user", "content": content}],
        "stream": False
    }

    response = requests.post(api_endpoint, json=payload, headers=headers, timeout=180)
    response.raise_for_status()
    return response.json()


def _extract_image_content(response: Dict) -> Optional[str]:
    """Extract image content from API response."""
    try:
        if "choices" not in response or len(response["choices"]) == 0:
            return None
        message = response["choices"][0].get("message", {})
        return message.get("content", "")
    except (KeyError, IndexError, TypeError):
        return None


def _save_image(image_content: str, output_path: str) -> str:
    """Save image from base64 or URL."""
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)

    if image_content.startswith("data:") or (
        not image_content.startswith("http") and
        "![image](" not in image_content and
        len(image_content) > 500
    ):
        if image_content.startswith("data:"):
            image_content = image_content.split(",", 1)[1]
        image_data = base64.b64decode(image_content)
        with open(output_path, "wb") as f:
            f.write(image_data)
    else:
        url = image_content
        if "![image](" in url:
            url = url.split("(")[1].rstrip(")")
        response = requests.get(url, timeout=60)
        response.raise_for_status()
        with open(output_path, "wb") as f:
            f.write(response.content)

    return output_path


def _build_series_cover_prompt(
    title: str,
    premise: str,
    genre: str,
    main_characters: List[Dict],
    art_style: str = "manhwa",
    color_palette: str = "vibrant"
) -> str:
    """Build prompt for series cover generation."""

    # Build character descriptions
    char_desc = ""
    for i, char in enumerate(main_characters[:2], 1):  # Max 2 main characters on cover
        char_desc += f"\n  Character {i}: {char.get('name', 'Unknown')} - {char.get('visual_traits', '')}"

    prompt = f"""Generate a stunning vertical webtoon series cover image.

TITLE: {title}
PREMISE: {premise}
GENRE: {genre}

MAIN CHARACTERS TO FEATURE:{char_desc}

STYLE REQUIREMENTS:
- Art style: {art_style} (clean lines, expressive eyes, detailed hair)
- Color palette: {color_palette}
- Composition: Vertical poster format (portrait orientation, 2:3 aspect ratio)
- Quality: High detail, professional webtoon cover quality

COMPOSITION GUIDELINES:
- Feature the main character(s) prominently
- Create an eye-catching, dramatic composition
- Include atmospheric elements that hint at the story's mood
- Leave some space at top for title text overlay (don't include text in image)
- Use dynamic poses or emotional expressions
- Background should complement but not overwhelm the characters

DO NOT include any text, titles, or words in the image.
Generate ONLY the illustration."""

    return prompt


def _build_chapter_cover_prompt(
    webtoon_title: str,
    chapter_number: int,
    chapter_title: str,
    chapter_synopsis: str,
    characters_in_chapter: List[Dict],
    art_style: str = "manhwa",
    color_palette: str = "vibrant"
) -> str:
    """Build prompt for chapter cover generation."""

    char_desc = ""
    for char in characters_in_chapter[:2]:
        char_desc += f"\n  - {char.get('name', 'Unknown')}: {char.get('visual_traits', '')}"

    prompt = f"""Generate a chapter cover/header image for a webtoon chapter.

WEBTOON: {webtoon_title}
CHAPTER {chapter_number}: {chapter_title}
SYNOPSIS: {chapter_synopsis}

CHARACTERS TO FEATURE:{char_desc if char_desc else " (scene-focused, minimal character presence)"}

STYLE REQUIREMENTS:
- Art style: {art_style}
- Color palette: {color_palette}
- Composition: Horizontal banner format (landscape orientation, 4:3 aspect ratio)
- Quality: Webtoon chapter header quality

COMPOSITION GUIDELINES:
- Create a scene that captures the chapter's mood/theme
- Can be more atmospheric/scene-focused than series cover
- Should intrigue readers about what happens in this chapter
- Leave space for chapter title overlay (don't include text)

DO NOT include any text, titles, or words in the image.
Generate ONLY the illustration."""

    return prompt


def generate_series_cover(
    webtoon_path: str,
    model: str = "hard",
    api_key: Optional[str] = None,
    api_base: Optional[str] = None,
    on_progress: Optional[Callable[[str], None]] = None
) -> CoverGenerationResult:
    """
    Generate a series cover for a webtoon.

    Args:
        webtoon_path: Path to webtoon.json
        model: Model (easy or hard)
        api_key: API key (defaults to env var)
        api_base: API base URL (defaults to env var)
        on_progress: Callback for progress updates

    Returns:
        CoverGenerationResult
    """
    api_key = api_key or os.getenv("NANO_BANANA_API_KEY")
    api_base = api_base or os.getenv("NANO_BANANA_API_BASE", DEFAULT_API_BASE)

    if not api_key:
        return CoverGenerationResult(
            success=False,
            cover_type="series",
            error="API key required"
        )

    try:
        webtoon_path = Path(webtoon_path)
        webtoon = json.loads(webtoon_path.read_text())

        title = webtoon.get("title", "Untitled")
        premise = webtoon.get("premise", "")
        genre = webtoon.get("genre", "fantasy")
        style = webtoon.get("style", {})
        art_style = style.get("art_style", "manhwa")
        color_palette = style.get("color_palette", "vibrant")

        # Get main characters
        main_characters = [c for c in webtoon.get("characters", []) if c.get("main", False)]
        if not main_characters:
            main_characters = webtoon.get("characters", [])[:2]

        if on_progress:
            on_progress(f"Building prompt for {title} series cover...")

        prompt = _build_series_cover_prompt(
            title=title,
            premise=premise,
            genre=genre,
            main_characters=main_characters,
            art_style=art_style,
            color_palette=color_palette
        )

        # Collect character reference images
        reference_images = []
        for char in main_characters[:2]:
            char_id = char.get("id", "")
            for ext in [".jpg", ".png"]:
                char_path = webtoon_path.parent / "assets" / "characters" / f"{char_id}{ext}"
                if char_path.exists():
                    reference_images.append(str(char_path))
                    break

        if on_progress:
            on_progress(f"Calling API with {len(reference_images)} reference images...")

        response = _call_api(
            prompt=prompt,
            api_key=api_key,
            api_base=api_base,
            model=model,
            reference_images=reference_images if reference_images else None
        )

        image_content = _extract_image_content(response)
        if not image_content:
            return CoverGenerationResult(
                success=False,
                cover_type="series",
                title=title,
                error="No image content in response"
            )

        # Save to covers folder
        output_dir = webtoon_path.parent / "assets" / "covers"
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / "series_cover.jpg"

        if on_progress:
            on_progress(f"Saving cover to {output_path}...")

        _save_image(image_content, str(output_path))

        return CoverGenerationResult(
            success=True,
            cover_type="series",
            timestamp=datetime.datetime.now().isoformat(),
            title=title,
            prompt=prompt,
            output_path=str(output_path),
            dimensions={"width": SERIES_COVER_WIDTH, "height": SERIES_COVER_HEIGHT},
            model_used=_map_model(model)
        )

    except Exception as e:
        return CoverGenerationResult(
            success=False,
            cover_type="series",
            error=str(e)
        )


def generate_chapter_cover(
    webtoon_path: str,
    chapter_number: int,
    model: str = "hard",
    api_key: Optional[str] = None,
    api_base: Optional[str] = None,
    on_progress: Optional[Callable[[str], None]] = None
) -> CoverGenerationResult:
    """
    Generate a chapter cover for a specific chapter.

    Args:
        webtoon_path: Path to webtoon.json
        chapter_number: Chapter number to generate cover for
        model: Model (easy or hard)
        api_key: API key (defaults to env var)
        api_base: API base URL (defaults to env var)
        on_progress: Callback for progress updates

    Returns:
        CoverGenerationResult
    """
    api_key = api_key or os.getenv("NANO_BANANA_API_KEY")
    api_base = api_base or os.getenv("NANO_BANANA_API_BASE", DEFAULT_API_BASE)

    if not api_key:
        return CoverGenerationResult(
            success=False,
            cover_type="chapter",
            error="API key required"
        )

    try:
        webtoon_path = Path(webtoon_path)
        webtoon = json.loads(webtoon_path.read_text())

        webtoon_title = webtoon.get("title", "Untitled")
        style = webtoon.get("style", {})
        art_style = style.get("art_style", "manhwa")
        color_palette = style.get("color_palette", "vibrant")

        # Find chapter
        chapter = None
        for ch in webtoon.get("chapters", []):
            if ch.get("number") == chapter_number:
                chapter = ch
                break

        if not chapter:
            return CoverGenerationResult(
                success=False,
                cover_type="chapter",
                error=f"Chapter {chapter_number} not found"
            )

        chapter_title = chapter.get("title", f"Chapter {chapter_number}")
        chapter_synopsis = chapter.get("synopsis", "")

        # Get characters appearing in this chapter
        char_ids_in_chapter = set()
        for scene in chapter.get("scenes", []):
            for segment in scene.get("segments", []):
                char_ids_in_chapter.update(segment.get("characters", []))

        characters_in_chapter = [
            c for c in webtoon.get("characters", [])
            if c.get("id") in char_ids_in_chapter
        ]

        if on_progress:
            on_progress(f"Building prompt for Chapter {chapter_number}: {chapter_title}...")

        prompt = _build_chapter_cover_prompt(
            webtoon_title=webtoon_title,
            chapter_number=chapter_number,
            chapter_title=chapter_title,
            chapter_synopsis=chapter_synopsis,
            characters_in_chapter=characters_in_chapter,
            art_style=art_style,
            color_palette=color_palette
        )

        # Collect character reference images
        reference_images = []
        for char in characters_in_chapter[:2]:
            char_id = char.get("id", "")
            for ext in [".jpg", ".png"]:
                char_path = webtoon_path.parent / "assets" / "characters" / f"{char_id}{ext}"
                if char_path.exists():
                    reference_images.append(str(char_path))
                    break

        if on_progress:
            on_progress(f"Calling API...")

        response = _call_api(
            prompt=prompt,
            api_key=api_key,
            api_base=api_base,
            model=model,
            reference_images=reference_images if reference_images else None
        )

        image_content = _extract_image_content(response)
        if not image_content:
            return CoverGenerationResult(
                success=False,
                cover_type="chapter",
                title=chapter_title,
                error="No image content in response"
            )

        # Save to covers folder
        output_dir = webtoon_path.parent / "assets" / "covers"
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / f"ch{chapter_number}_cover.jpg"

        if on_progress:
            on_progress(f"Saving cover to {output_path}...")

        _save_image(image_content, str(output_path))

        return CoverGenerationResult(
            success=True,
            cover_type="chapter",
            timestamp=datetime.datetime.now().isoformat(),
            title=chapter_title,
            prompt=prompt,
            output_path=str(output_path),
            dimensions={"width": CHAPTER_COVER_WIDTH, "height": CHAPTER_COVER_HEIGHT},
            model_used=_map_model(model)
        )

    except Exception as e:
        return CoverGenerationResult(
            success=False,
            cover_type="chapter",
            error=str(e)
        )


def generate_all_covers(
    webtoon_path: str,
    model: str = "hard",
    include_series: bool = True,
    include_chapters: bool = True,
    api_key: Optional[str] = None,
    api_base: Optional[str] = None,
    on_progress: Optional[Callable[[str], None]] = None
) -> Dict[str, Any]:
    """
    Generate all covers for a webtoon (series + all chapters).

    Args:
        webtoon_path: Path to webtoon.json
        model: Model (easy or hard)
        include_series: Generate series cover
        include_chapters: Generate chapter covers
        api_key: API key
        api_base: API base URL
        on_progress: Progress callback

    Returns:
        Dict with results for each cover
    """
    webtoon_path = Path(webtoon_path)
    webtoon = json.loads(webtoon_path.read_text())

    results = {
        "webtoon": webtoon.get("title"),
        "series_cover": None,
        "chapter_covers": []
    }

    if include_series:
        if on_progress:
            on_progress("Generating series cover...")
        result = generate_series_cover(
            webtoon_path=str(webtoon_path),
            model=model,
            api_key=api_key,
            api_base=api_base,
            on_progress=on_progress
        )
        results["series_cover"] = result.to_dict()

    if include_chapters:
        chapters = webtoon.get("chapters", [])
        for chapter in chapters:
            ch_num = chapter.get("number")
            if on_progress:
                on_progress(f"Generating Chapter {ch_num} cover...")
            result = generate_chapter_cover(
                webtoon_path=str(webtoon_path),
                chapter_number=ch_num,
                model=model,
                api_key=api_key,
                api_base=api_base,
                on_progress=on_progress
            )
            results["chapter_covers"].append(result.to_dict())

    return results
