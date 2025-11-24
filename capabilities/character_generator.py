"""
Character Generation Capability

Core module for generating character reference images.
Can be called from CLI, UI, or API.

Usage:
    from capabilities.character_generator import generate_character, generate_characters_batch

    # Generate single character
    result = generate_character(
        name="Elara Vance",
        visual_traits="Female, early 20s, auburn hair...",
        character_id="elara_vance",
        art_style="manhwa",
        model="hard",
        output_dir="assets/characters"
    )

    # Generate all characters from webtoon.json
    result = generate_characters_batch(
        webtoon_path="webtoon.json",
        model="hard"
    )
"""

import json
import base64
import os
import datetime
import time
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


@dataclass
class CharacterGenerationResult:
    """Result of character generation."""
    success: bool
    character_id: str
    character_name: str = ""
    timestamp: str = ""
    input_params: Dict[str, Any] = field(default_factory=dict)
    prompt: str = ""
    output_path: str = ""
    model_used: str = ""
    usage: Dict[str, Any] = field(default_factory=dict)
    error: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    def save_metadata(self, path: Path):
        """Save metadata to JSON file."""
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w") as f:
            json.dump(self.to_dict(), f, indent=2)


@dataclass
class BatchCharacterResult:
    """Result of batch character generation."""
    success: bool
    webtoon_id: str
    model: str
    started_at: str
    completed_at: str = ""
    duration_seconds: float = 0
    total_characters: int = 0
    successful: int = 0
    failed: int = 0
    characters: List[Dict[str, Any]] = field(default_factory=list)
    output_dir: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _map_model(model: str) -> str:
    """Map easy/hard to actual model name."""
    if model.lower() == "easy":
        return DEFAULT_MODEL
    elif model.lower() == "hard":
        return COMPLEX_MODEL
    return model


def _build_character_prompt(
    name: str,
    visual_traits: str,
    art_style: str = "manhwa",
    color_palette: str = "vibrant",
    pose: str = "reference_sheet",
    expression: str = "neutral",
    background: str = "pure white"
) -> str:
    """Build optimized prompt for character reference sheet generation."""

    pose_descriptions = {
        "reference_sheet": "character reference sheet, front view and three-quarter view, clear full body pose with arms slightly away from body",
        "portrait": "head and shoulders portrait, front facing, neutral pose",
        "full_body": "full body standing pose, T-pose or arms relaxed at sides, front view",
        "bust": "bust shot from chest up, front facing",
        "profile": "side profile view, clean silhouette",
        "three_quarter": "three-quarter view, slight turn"
    }

    pose_desc = pose_descriptions.get(pose, pose_descriptions["reference_sheet"])

    prompt_parts = [
        "Character reference sheet for webtoon production",
        f"{art_style} art style",
        f"{color_palette} color palette",
        f"Character: {name}",
        f"Key visual traits to emphasize: {visual_traits}",
        f"Pose: {pose_desc}",
        f"Expression: {expression}",
        f"Background: {background}, no environment details",
        "Clean lines, professional character design",
        "Consistent proportions for repeated use in scenes",
        "Focus on distinguishing features for visual consistency",
        "No text, no watermarks, no logos"
    ]

    return ". ".join(prompt_parts)


def _call_api(
    prompt: str,
    api_key: str,
    api_base: str,
    model: str
) -> Dict:
    """Call the image generation API."""
    model = _map_model(model)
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

    response = requests.post(api_endpoint, json=payload, headers=headers, timeout=120)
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

    # Check if base64
    if image_content.startswith("data:") or (
        not image_content.startswith("http") and
        "![image](" not in image_content and
        len(image_content) > 500
    ):
        # Base64 data
        if image_content.startswith("data:"):
            image_content = image_content.split(",", 1)[1]
        image_data = base64.b64decode(image_content)
        with open(output_path, "wb") as f:
            f.write(image_data)
    else:
        # URL - download it
        url = image_content
        if "![image](" in url:
            url = url.split("(")[1].rstrip(")")
        response = requests.get(url, timeout=60)
        response.raise_for_status()
        with open(output_path, "wb") as f:
            f.write(response.content)

    return output_path


def _load_reference_image(image_path: str) -> Optional[str]:
    """Load an image file and return base64 encoded data."""
    try:
        path = Path(image_path)
        if not path.exists():
            return None

        with open(path, "rb") as f:
            image_data = f.read()

        # Determine mime type
        ext = path.suffix.lower()
        mime_types = {
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".png": "image/png",
            ".gif": "image/gif",
            ".webp": "image/webp"
        }
        mime_type = mime_types.get(ext, "image/jpeg")

        b64_data = base64.b64encode(image_data).decode("utf-8")
        return f"data:{mime_type};base64,{b64_data}"
    except Exception:
        return None


def _call_api_with_image(
    prompt: str,
    image_data: str,
    api_key: str,
    api_base: str,
    model: str
) -> Dict:
    """Call the image generation API with a reference image."""
    model = _map_model(model)
    api_endpoint = f"{api_base.rstrip('/')}/v1/chat/completions"

    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Authorization": f"Bearer {api_key}"
    }

    # Multi-modal message with image and text
    payload = {
        "model": model,
        "messages": [
            {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {"url": image_data}
                    },
                    {
                        "type": "text",
                        "text": prompt
                    }
                ]
            }
        ],
        "stream": False
    }

    response = requests.post(api_endpoint, json=payload, headers=headers, timeout=180)
    response.raise_for_status()
    return response.json()


def stylize_character_from_photo(
    name: str,
    reference_image: str,
    character_id: Optional[str] = None,
    art_style: str = "manhwa",
    color_palette: str = "vibrant",
    pose: str = "reference_sheet",
    background: str = "pure white",
    model: str = "hard",
    output_dir: str = "assets/characters",
    api_key: Optional[str] = None,
    api_base: Optional[str] = None,
    save_metadata: bool = True,
    on_progress: Optional[Callable[[str], None]] = None
) -> CharacterGenerationResult:
    """
    Transform a real photo into a stylized character reference sheet.

    Takes a user's photo and generates a character reference sheet in the
    specified art style (manhwa, anime, etc.) while preserving the person's
    key features and likeness.

    Args:
        name: Character name
        reference_image: Path to the reference photo to stylize
        character_id: ID for output filename (defaults to snake_case of name)
        art_style: Target art style (manhwa, manga, anime, etc.)
        color_palette: Color palette for the style
        pose: Output pose type (reference_sheet, portrait, etc.)
        background: Background description
        model: Model (easy or hard)
        output_dir: Output directory
        api_key: API key (defaults to env var)
        api_base: API base URL (defaults to env var)
        save_metadata: Whether to save metadata JSON
        on_progress: Callback for progress updates

    Returns:
        CharacterGenerationResult with success status and path to stylized image
    """
    api_key = api_key or os.getenv("NANO_BANANA_API_KEY")
    api_base = api_base or os.getenv("NANO_BANANA_API_BASE", DEFAULT_API_BASE)

    char_id = character_id or name.lower().replace(" ", "_")

    if not api_key:
        return CharacterGenerationResult(
            success=False,
            character_id=char_id,
            character_name=name,
            error="API key required"
        )

    try:
        if on_progress:
            on_progress(f"Loading reference image for {name}")

        # Load reference image
        image_data = _load_reference_image(reference_image)
        if not image_data:
            return CharacterGenerationResult(
                success=False,
                character_id=char_id,
                character_name=name,
                error=f"Could not load reference image: {reference_image}"
            )

        if on_progress:
            on_progress(f"Building stylization prompt for {name}")

        # Build style transformation prompt
        pose_descriptions = {
            "reference_sheet": "character reference sheet showing front view and three-quarter view, full body with arms slightly away from body",
            "portrait": "head and shoulders portrait, front facing",
            "full_body": "full body standing pose, arms relaxed, front view",
            "bust": "bust shot from chest up, front facing",
        }
        pose_desc = pose_descriptions.get(pose, pose_descriptions["reference_sheet"])

        prompt = f"""Transform this photo into a {art_style} style character reference sheet for webtoon production.

CRITICAL REQUIREMENTS:
1. PRESERVE the person's key facial features, face shape, and overall likeness
2. Convert to {art_style} art style with {color_palette} colors
3. Create: {pose_desc}
4. Background: {background}, completely clean, no environment

STYLE TRANSFORMATION:
- Apply {art_style} stylization (clean lines, stylized proportions)
- Maintain recognizable likeness to the original photo
- Use {color_palette} color palette
- Professional character design quality
- Consistent proportions suitable for reuse in comic panels

CHARACTER NAME: {name}

OUTPUT: A clean character reference sheet in {art_style} style, white background, no text or watermarks."""

        if on_progress:
            on_progress(f"Generating stylized character for {name}")

        # Call API with image
        response = _call_api_with_image(
            prompt=prompt,
            image_data=image_data,
            api_key=api_key,
            api_base=api_base,
            model=model
        )

        # Extract image
        image_content = _extract_image_content(response)
        if not image_content:
            return CharacterGenerationResult(
                success=False,
                character_id=char_id,
                character_name=name,
                error="No image content in response"
            )

        if on_progress:
            on_progress(f"Saving stylized image for {name}")

        # Setup output path
        output_dir_path = Path(output_dir)
        output_dir_path.mkdir(parents=True, exist_ok=True)
        output_path = str(output_dir_path / f"{char_id}.png")

        # Save image
        _save_image(image_content, output_path)

        # Build result
        result = CharacterGenerationResult(
            success=True,
            character_id=char_id,
            character_name=name,
            timestamp=datetime.datetime.now().isoformat(),
            input_params={
                "name": name,
                "reference_image": reference_image,
                "art_style": art_style,
                "color_palette": color_palette,
                "pose": pose,
                "background": background,
                "model": model,
                "transformation": "photo_to_style"
            },
            prompt=prompt,
            output_path=output_path,
            model_used=_map_model(model),
            usage=response.get("usage", {})
        )

        # Save metadata
        if save_metadata:
            metadata_dir = output_dir_path / "metadata"
            metadata_dir.mkdir(parents=True, exist_ok=True)
            result.save_metadata(metadata_dir / f"{char_id}.json")

        return result

    except Exception as e:
        return CharacterGenerationResult(
            success=False,
            character_id=char_id,
            character_name=name,
            timestamp=datetime.datetime.now().isoformat(),
            error=str(e)
        )


def generate_character(
    name: str,
    visual_traits: str,
    character_id: Optional[str] = None,
    art_style: str = "manhwa",
    color_palette: str = "vibrant",
    pose: str = "reference_sheet",
    expression: str = "neutral",
    background: str = "pure white",
    model: str = "hard",
    output_dir: str = "assets/characters",
    api_key: Optional[str] = None,
    api_base: Optional[str] = None,
    save_metadata: bool = True,
    on_progress: Optional[Callable[[str], None]] = None,
    reference_image: Optional[str] = None
) -> CharacterGenerationResult:
    """
    Generate a character reference image.

    If reference_image is provided, the photo will be transformed into the
    specified art style while preserving likeness. Otherwise, generates
    a new character from the visual_traits description.

    Args:
        name: Character name
        visual_traits: Detailed visual description
        character_id: ID for output filename (defaults to snake_case of name)
        art_style: Art style (manhwa, manga, anime, etc.)
        color_palette: Color palette
        pose: Pose type (reference_sheet, portrait, full_body, etc.)
        expression: Facial expression
        background: Background description
        model: Model (easy or hard)
        output_dir: Output directory
        api_key: API key (defaults to env var)
        api_base: API base URL (defaults to env var)
        save_metadata: Whether to save metadata JSON
        on_progress: Callback for progress updates

    Returns:
        CharacterGenerationResult with success status and path
    """
    # If reference image provided, use style transformation instead
    if reference_image:
        return stylize_character_from_photo(
            name=name,
            reference_image=reference_image,
            character_id=character_id,
            art_style=art_style,
            color_palette=color_palette,
            pose=pose,
            background=background,
            model=model,
            output_dir=output_dir,
            api_key=api_key,
            api_base=api_base,
            save_metadata=save_metadata,
            on_progress=on_progress
        )

    api_key = api_key or os.getenv("NANO_BANANA_API_KEY")
    api_base = api_base or os.getenv("NANO_BANANA_API_BASE", DEFAULT_API_BASE)

    char_id = character_id or name.lower().replace(" ", "_")

    if not api_key:
        return CharacterGenerationResult(
            success=False,
            character_id=char_id,
            character_name=name,
            error="API key required"
        )

    try:
        if on_progress:
            on_progress(f"Building prompt for {name}")

        # Build prompt
        prompt = _build_character_prompt(
            name=name,
            visual_traits=visual_traits,
            art_style=art_style,
            color_palette=color_palette,
            pose=pose,
            expression=expression,
            background=background
        )

        if on_progress:
            on_progress(f"Calling API for {name}")

        # Call API
        response = _call_api(
            prompt=prompt,
            api_key=api_key,
            api_base=api_base,
            model=model
        )

        # Extract image
        image_content = _extract_image_content(response)
        if not image_content:
            return CharacterGenerationResult(
                success=False,
                character_id=char_id,
                character_name=name,
                error="No image content in response"
            )

        if on_progress:
            on_progress(f"Saving image for {name}")

        # Setup output path
        output_dir_path = Path(output_dir)
        output_dir_path.mkdir(parents=True, exist_ok=True)
        output_path = str(output_dir_path / f"{char_id}.png")

        # Save image
        _save_image(image_content, output_path)

        # Build result
        result = CharacterGenerationResult(
            success=True,
            character_id=char_id,
            character_name=name,
            timestamp=datetime.datetime.now().isoformat(),
            input_params={
                "name": name,
                "visual_traits": visual_traits,
                "art_style": art_style,
                "color_palette": color_palette,
                "pose": pose,
                "expression": expression,
                "background": background,
                "model": model
            },
            prompt=prompt,
            output_path=output_path,
            model_used=_map_model(model),
            usage=response.get("usage", {})
        )

        # Save metadata
        if save_metadata:
            metadata_dir = output_dir_path / "metadata"
            metadata_dir.mkdir(parents=True, exist_ok=True)
            result.save_metadata(metadata_dir / f"{char_id}.json")

        return result

    except Exception as e:
        return CharacterGenerationResult(
            success=False,
            character_id=char_id,
            character_name=name,
            timestamp=datetime.datetime.now().isoformat(),
            error=str(e)
        )


def generate_characters_batch(
    webtoon_path: str,
    model: str = "hard",
    on_progress: Optional[Callable[[int, int, str], None]] = None,
    on_character_complete: Optional[Callable[[CharacterGenerationResult], None]] = None
) -> BatchCharacterResult:
    """
    Generate all characters from a webtoon.json file.

    Args:
        webtoon_path: Path to webtoon.json
        model: Model (easy or hard)
        on_progress: Callback(current, total, message) for progress updates
        on_character_complete: Callback(result) when each character completes

    Returns:
        BatchCharacterResult with all character results
    """
    webtoon_path = Path(webtoon_path)
    webtoon = json.loads(webtoon_path.read_text())

    characters = webtoon.get("characters", [])
    if not characters:
        return BatchCharacterResult(
            success=False,
            webtoon_id=webtoon.get("id", ""),
            model=model,
            started_at=datetime.datetime.now().isoformat()
        )

    output_dir = webtoon_path.parent / "assets" / "characters"
    output_dir.mkdir(parents=True, exist_ok=True)

    result = BatchCharacterResult(
        success=True,
        webtoon_id=webtoon["id"],
        model=model,
        started_at=datetime.datetime.now().isoformat(),
        total_characters=len(characters),
        output_dir=str(output_dir)
    )

    start_time = time.time()

    for i, character in enumerate(characters):
        if on_progress:
            on_progress(i + 1, len(characters), f"Generating {character['name']}")

        char_result = generate_character(
            name=character["name"],
            visual_traits=character["visual_traits"],
            character_id=character["id"],
            art_style=webtoon["style"]["art_style"],
            color_palette=webtoon["style"].get("color_palette", "vibrant"),
            model=model,
            output_dir=str(output_dir),
            save_metadata=True
        )

        result.characters.append(char_result.to_dict())

        if char_result.success:
            result.successful += 1
        else:
            result.failed += 1

        if on_character_complete:
            on_character_complete(char_result)

        time.sleep(2)  # Rate limiting

    # Finalize
    result.completed_at = datetime.datetime.now().isoformat()
    result.duration_seconds = time.time() - start_time
    result.success = result.failed == 0

    # Save batch metadata
    metadata_dir = output_dir / "metadata"
    metadata_dir.mkdir(parents=True, exist_ok=True)
    batch_meta_path = metadata_dir / "characters_batch_metadata.json"
    with open(batch_meta_path, "w") as f:
        json.dump(result.to_dict(), f, indent=2)

    return result
