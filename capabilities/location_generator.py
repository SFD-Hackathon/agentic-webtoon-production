"""
Location Generation Capability

Core module for generating location/background reference images.
Can be called from CLI, UI, or API.

Usage:
    from capabilities.location_generator import generate_location, generate_locations_batch

    # Generate single location
    result = generate_location(
        name="Elara's Attic Studio",
        description="A cramped but cozy attic apartment...",
        location_id="elaras_attic_studio",
        art_style="manhwa",
        model="hard",
        output_dir="assets/locations"
    )

    # Generate all locations from webtoon.json
    result = generate_locations_batch(
        webtoon_path="webtoon.json",
        model="hard"
    )
"""

import json
import base64
import os
import datetime
import time
import shutil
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

# Location image dimensions
LOCATION_WIDTH = 800
LOCATION_HEIGHT = 600


@dataclass
class LocationGenerationResult:
    """Result of location generation."""
    success: bool
    location_id: str
    location_name: str = ""
    timestamp: str = ""
    input_params: Dict[str, Any] = field(default_factory=dict)
    prompt: str = ""
    output_path: str = ""
    raw_path: str = ""
    dimensions: Dict[str, int] = field(default_factory=dict)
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
class BatchLocationResult:
    """Result of batch location generation."""
    success: bool
    webtoon_id: str
    model: str
    started_at: str
    completed_at: str = ""
    duration_seconds: float = 0
    total_locations: int = 0
    successful: int = 0
    failed: int = 0
    locations: List[Dict[str, Any]] = field(default_factory=list)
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


def _build_location_prompt(
    name: str,
    description: str,
    art_style: str = "manhwa",
    color_palette: str = "vibrant",
    time_of_day: str = "day",
    mood: str = "neutral",
    view_type: str = "wide"
) -> str:
    """Build optimized prompt for location reference image generation."""

    view_descriptions = {
        "wide": "wide establishing shot showing the full environment",
        "medium": "medium shot showing key architectural features",
        "detail": "detailed view of distinctive environmental elements",
        "panoramic": "panoramic view capturing the full scope of the location"
    }
    view_desc = view_descriptions.get(view_type, view_descriptions["wide"])

    time_lighting = {
        "dawn": "soft golden dawn light, long shadows, pink and orange sky tones",
        "day": "bright natural daylight, clear visibility",
        "afternoon": "warm afternoon light, golden hour approaching",
        "dusk": "dramatic sunset lighting, purple and orange sky",
        "night": "nighttime atmosphere, artificial lights, moonlight",
        "overcast": "soft diffused light, cloudy sky, muted shadows"
    }
    lighting = time_lighting.get(time_of_day, time_lighting["day"])

    prompt_parts = [
        "Location reference image for webtoon production",
        f"{art_style} style background art",
        f"{color_palette} color palette",
        f"Location: {name}",
        f"Environment description: {description}",
        f"{view_desc}",
        f"Lighting: {lighting}",
        f"{mood} atmosphere",
        "Empty scene - no characters or people",
        "Detailed background suitable for webtoon panels",
        "Consistent perspective and lighting for reference use",
        "No text, no watermarks, no logos",
        f"Output image should be {LOCATION_WIDTH}px wide, {LOCATION_HEIGHT}px tall"
    ]

    return ". ".join(prompt_parts)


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

    if reference_images:
        for img in reference_images[:10]:
            try:
                if img.startswith("http"):
                    content.append({
                        "type": "image_url",
                        "image_url": {"url": img}
                    })
                elif os.path.exists(img):
                    with open(img, "rb") as f:
                        b64 = base64.standard_b64encode(f.read()).decode("utf-8")
                    ext = Path(img).suffix.lower()
                    media = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png"}.get(ext.lstrip("."), "image/jpeg")
                    content.append({
                        "type": "image_url",
                        "image_url": {"url": f"data:{media};base64,{b64}"}
                    })
            except:
                continue

    payload = {
        "model": model,
        "messages": [{"role": "user", "content": content}],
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


def _resize_image(image_path: str, target_width: int, target_height: int) -> str:
    """Resize image to target dimensions."""
    try:
        from PIL import Image
    except ImportError:
        return image_path

    img = Image.open(image_path)
    original_width, original_height = img.size

    if original_width == target_width and original_height == target_height:
        return image_path

    target_ratio = target_width / target_height
    original_ratio = original_width / original_height

    if original_ratio > target_ratio:
        new_height = target_height
        new_width = int(original_width * (target_height / original_height))
    else:
        new_width = target_width
        new_height = int(original_height * (target_width / original_width))

    img_resized = img.resize((new_width, new_height), Image.Resampling.LANCZOS)

    left = (new_width - target_width) // 2
    top = (new_height - target_height) // 2
    right = left + target_width
    bottom = top + target_height

    img_cropped = img_resized.crop((left, top, right, bottom))
    img_cropped.save(image_path, quality=95)
    return image_path


def generate_location(
    name: str,
    description: str,
    location_id: str,
    art_style: str = "manhwa",
    color_palette: str = "vibrant",
    time_of_day: str = "day",
    mood: str = "neutral",
    view_type: str = "wide",
    model: str = "hard",
    output_dir: str = "assets/locations",
    reference_images: Optional[List[str]] = None,
    api_key: Optional[str] = None,
    api_base: Optional[str] = None,
    save_metadata: bool = True,
    on_progress: Optional[Callable[[str], None]] = None
) -> LocationGenerationResult:
    """
    Generate a location reference image.

    Args:
        name: Location name
        description: Detailed location description
        location_id: ID for output filename
        art_style: Art style (manhwa, manga, anime, etc.)
        color_palette: Color palette
        time_of_day: Time of day (dawn, day, afternoon, dusk, night, overcast)
        mood: Mood/atmosphere
        view_type: View type (wide, medium, detail, panoramic)
        model: Model (easy or hard)
        output_dir: Output directory
        reference_images: Reference image paths/URLs
        api_key: API key (defaults to env var)
        api_base: API base URL (defaults to env var)
        save_metadata: Whether to save metadata JSON
        on_progress: Callback for progress updates

    Returns:
        LocationGenerationResult with success status and path
    """
    api_key = api_key or os.getenv("NANO_BANANA_API_KEY")
    api_base = api_base or os.getenv("NANO_BANANA_API_BASE", DEFAULT_API_BASE)

    if not api_key:
        return LocationGenerationResult(
            success=False,
            location_id=location_id,
            location_name=name,
            error="API key required"
        )

    try:
        if on_progress:
            on_progress(f"Building prompt for {name}")

        # Build prompt
        prompt = _build_location_prompt(
            name=name,
            description=description,
            art_style=art_style,
            color_palette=color_palette,
            time_of_day=time_of_day,
            mood=mood,
            view_type=view_type
        )

        if on_progress:
            on_progress(f"Calling API for {name}")

        # Call API
        response = _call_api(
            prompt=prompt,
            api_key=api_key,
            api_base=api_base,
            model=model,
            reference_images=reference_images
        )

        # Extract image
        image_content = _extract_image_content(response)
        if not image_content:
            return LocationGenerationResult(
                success=False,
                location_id=location_id,
                location_name=name,
                error="No image content in response"
            )

        if on_progress:
            on_progress(f"Saving image for {name}")

        # Setup output paths
        output_dir_path = Path(output_dir)
        raw_dir = output_dir_path / "raw"
        output_dir_path.mkdir(parents=True, exist_ok=True)
        raw_dir.mkdir(parents=True, exist_ok=True)

        output_path = str(output_dir_path / f"{location_id}.jpg")
        raw_path = str(raw_dir / f"{location_id}.jpg")

        # Save raw image
        _save_image(image_content, raw_path)

        # Copy and resize
        shutil.copy(raw_path, output_path)
        _resize_image(output_path, LOCATION_WIDTH, LOCATION_HEIGHT)

        # Build result
        result = LocationGenerationResult(
            success=True,
            location_id=location_id,
            location_name=name,
            timestamp=datetime.datetime.now().isoformat(),
            input_params={
                "name": name,
                "description": description,
                "art_style": art_style,
                "color_palette": color_palette,
                "time_of_day": time_of_day,
                "mood": mood,
                "view_type": view_type,
                "reference_images": reference_images,
                "model": model
            },
            prompt=prompt,
            output_path=output_path,
            raw_path=raw_path,
            dimensions={"width": LOCATION_WIDTH, "height": LOCATION_HEIGHT},
            model_used=_map_model(model),
            usage=response.get("usage", {})
        )

        # Save metadata
        if save_metadata:
            metadata_dir = output_dir_path / "metadata"
            metadata_dir.mkdir(parents=True, exist_ok=True)
            result.save_metadata(metadata_dir / f"{location_id}.json")

        return result

    except Exception as e:
        return LocationGenerationResult(
            success=False,
            location_id=location_id,
            location_name=name,
            timestamp=datetime.datetime.now().isoformat(),
            error=str(e)
        )


def generate_locations_batch(
    webtoon_path: str,
    model: str = "hard",
    on_progress: Optional[Callable[[int, int, str], None]] = None,
    on_location_complete: Optional[Callable[[LocationGenerationResult], None]] = None
) -> BatchLocationResult:
    """
    Generate all locations from a webtoon.json file.

    Args:
        webtoon_path: Path to webtoon.json
        model: Model (easy or hard)
        on_progress: Callback(current, total, message) for progress updates
        on_location_complete: Callback(result) when each location completes

    Returns:
        BatchLocationResult with all location results
    """
    webtoon_path = Path(webtoon_path)
    webtoon = json.loads(webtoon_path.read_text())

    locations = webtoon.get("locations", [])
    if not locations:
        return BatchLocationResult(
            success=False,
            webtoon_id=webtoon.get("id", ""),
            model=model,
            started_at=datetime.datetime.now().isoformat()
        )

    output_dir = webtoon_path.parent / "assets" / "locations"
    output_dir.mkdir(parents=True, exist_ok=True)

    result = BatchLocationResult(
        success=True,
        webtoon_id=webtoon["id"],
        model=model,
        started_at=datetime.datetime.now().isoformat(),
        total_locations=len(locations),
        output_dir=str(output_dir)
    )

    start_time = time.time()

    for i, location in enumerate(locations):
        if on_progress:
            on_progress(i + 1, len(locations), f"Generating {location['name']}")

        loc_result = generate_location(
            name=location["name"],
            description=location["description"],
            location_id=location["id"],
            art_style=webtoon["style"]["art_style"],
            color_palette=webtoon["style"].get("color_palette", "vibrant"),
            model=model,
            output_dir=str(output_dir),
            save_metadata=True
        )

        result.locations.append(loc_result.to_dict())

        if loc_result.success:
            result.successful += 1
        else:
            result.failed += 1

        if on_location_complete:
            on_location_complete(loc_result)

        time.sleep(2)  # Rate limiting

    # Finalize
    result.completed_at = datetime.datetime.now().isoformat()
    result.duration_seconds = time.time() - start_time
    result.success = result.failed == 0

    # Save batch metadata
    metadata_dir = output_dir / "metadata"
    metadata_dir.mkdir(parents=True, exist_ok=True)
    batch_meta_path = metadata_dir / "locations_batch_metadata.json"
    with open(batch_meta_path, "w") as f:
        json.dump(result.to_dict(), f, indent=2)

    return result
