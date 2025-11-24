"""
Image Generation Capability

Core module for generating webtoon segment images.
Can be called from CLI, UI, or API.

Usage:
    from capabilities.image_generator import generate_segment, generate_chapter

    # Generate single segment
    result = generate_segment(
        description="Wide shot of attic studio at dawn",
        segment_id="ch1_s1_seg01",
        art_style="manhwa",
        shot_type="wide",
        mood="melancholic",
        height_hint="tall",
        model="hard",
        output_dir="assets/chapters/ch1",
        reference_images=["assets/locations/studio.jpg"]
    )

    # Generate entire chapter
    result = generate_chapter(
        webtoon_path="webtoon.json",
        chapter_number=1,
        model="hard"
    )
"""

import json
import base64
import os
import datetime
import shutil
import time
from pathlib import Path
from typing import Optional, List, Dict, Any, Callable
from dataclasses import dataclass, field, asdict
from urllib.parse import urlparse

import requests
from dotenv import load_dotenv

# Load environment
load_dotenv()

# API Configuration
DEFAULT_API_BASE = "https://ai.t8star.cn"
DEFAULT_MODEL = "gemini-2.5-flash-image"
COMPLEX_MODEL = "gemini-3-pro-image-preview"
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB
MAX_REFERENCE_IMAGES = 10

# Height mapping
HEIGHT_MAP = {
    "short": 400,
    "standard": 600,
    "tall": 900,
    "dramatic": 1200
}


@dataclass
class ImageGenerationResult:
    """Result of a single image generation."""
    success: bool
    segment_id: str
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
class ChapterGenerationResult:
    """Result of chapter generation."""
    success: bool
    chapter_id: str
    chapter_number: int
    title: str
    model: str
    started_at: str
    completed_at: str = ""
    duration_seconds: float = 0
    total_segments: int = 0
    successful_segments: int = 0
    failed_segments: int = 0
    scenes: List[Dict[str, Any]] = field(default_factory=list)
    output_dir: str = ""
    metadata_dir: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _is_url(string: str) -> bool:
    """Check if a string is a valid URL."""
    try:
        result = urlparse(string)
        return all([result.scheme, result.netloc])
    except:
        return False


def _encode_image_to_base64(image_path: str) -> str:
    """Convert local image file to base64."""
    with open(image_path, "rb") as f:
        return base64.standard_b64encode(f.read()).decode("utf-8")


def _get_image_media_type(image_path: str) -> str:
    """Determine image media type from file extension."""
    ext = Path(image_path).suffix.lower()
    media_types = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".gif": "image/gif",
        ".webp": "image/webp",
    }
    return media_types.get(ext, "image/jpeg")


def _map_model(model: str) -> str:
    """Map easy/hard to actual model name."""
    if model.lower() == "easy":
        return DEFAULT_MODEL
    elif model.lower() == "hard":
        return COMPLEX_MODEL
    return model


def _get_canvas_template_path(height_hint: str) -> Optional[str]:
    """Get canvas template path if it exists."""
    project_root = Path(__file__).parent.parent
    template_path = project_root / "assets" / "templates" / f"canvas_{height_hint}.png"
    return str(template_path) if template_path.exists() else None


def _prepare_message_content(prompt: str, reference_images: Optional[List[str]] = None) -> List[Dict]:
    """Prepare message content with text and optional images."""
    content = [{"type": "text", "text": prompt}]

    if reference_images:
        for i, image_source in enumerate(reference_images[:MAX_REFERENCE_IMAGES]):
            try:
                if _is_url(image_source):
                    content.append({
                        "type": "image_url",
                        "image_url": {"url": image_source}
                    })
                else:
                    if not os.path.exists(image_source):
                        continue
                    file_size = os.path.getsize(image_source)
                    if file_size > MAX_FILE_SIZE:
                        continue

                    b64_image = _encode_image_to_base64(image_source)
                    media_type = _get_image_media_type(image_source)
                    content.append({
                        "type": "image_url",
                        "image_url": {"url": f"data:{media_type};base64,{b64_image}"}
                    })
            except Exception:
                continue

    return content


def _extract_identity_features(visual_traits: str) -> str:
    """Extract critical identity features (hair color, eye color) from visual traits."""
    import re

    identity_features = []
    traits_lower = visual_traits.lower()

    # Hair color patterns
    hair_colors = ["auburn", "black", "blonde", "brown", "red", "white", "silver", "gray", "grey",
                   "pink", "blue", "purple", "green", "orange", "chestnut", "platinum", "golden"]
    for color in hair_colors:
        if color in traits_lower and "hair" in traits_lower:
            # Find the hair description
            hair_match = re.search(rf'({color}\s+hair|\b{color}\b[^,]*hair)', traits_lower)
            if hair_match:
                identity_features.append(f"{color.upper()} HAIR")
                break

    # Eye color patterns
    eye_colors = ["hazel", "brown", "blue", "green", "amber", "golden", "violet", "red",
                  "black", "gray", "grey", "silver"]
    for color in eye_colors:
        if color in traits_lower and "eye" in traits_lower:
            identity_features.append(f"{color.upper()} EYES")
            break

    return ", ".join(identity_features) if identity_features else ""


def _build_webtoon_prompt(
    description: str,
    art_style: str = "manhwa",
    color_palette: str = "vibrant",
    shot_type: str = "medium",
    mood: str = "neutral",
    height_hint: str = "standard",
    canvas_width: int = 800,
    characters: Optional[List[str]] = None,
    use_canvas_template: bool = True,
    has_scene_continuity: bool = False,
    reference_guide: Optional[str] = None
) -> str:
    """Build optimized prompt for webtoon segment generation."""
    height = HEIGHT_MAP.get(height_hint, 600)

    prompt_parts = []

    if use_canvas_template:
        prompt_parts.append(
            f"Draw on the provided {canvas_width}x{height} white canvas. "
            "Fill the ENTIRE canvas with the artwork, maintaining the exact dimensions"
        )

    prompt_parts.extend([
        f"{art_style} webtoon style",
        f"{color_palette} color palette",
        f"{shot_type.replace('_', ' ')} shot",
        description,
    ])

    # Emphasize character identity features STRONGLY
    if characters:
        prompt_parts.append(f"Characters: {', '.join(characters)}")

        # Extract and emphasize critical identity features
        identity_emphasis = []
        for char_desc in characters:
            identity = _extract_identity_features(char_desc)
            if identity:
                identity_emphasis.append(identity)

        if identity_emphasis:
            prompt_parts.append(
                f"CRITICAL CHARACTER IDENTITY - MUST MATCH EXACTLY: {'; '.join(identity_emphasis)}. "
                "Hair color and eye color MUST be consistent with character descriptions - do NOT change or substitute colors"
            )

    # Add detailed reference image guide
    if reference_guide:
        prompt_parts.append(f"REFERENCE IMAGES PROVIDED: {reference_guide}")
        if has_scene_continuity:
            prompt_parts.append(
                "CRITICAL: For clothing and appearance, follow the PREVIOUS SCENE IMAGES exactly - "
                "characters must wear the SAME clothing as shown in those images. "
                "Use character reference sheets ONLY for facial features and identity, NOT for clothing"
            )

    prompt_parts.extend([
        f"{mood} mood and atmosphere",
        "Vertical webtoon panel format",
        f"Output image MUST be exactly {canvas_width}px wide and {height}px tall",
        "Clean lines, professional webtoon art quality",
        "No text, speech bubbles, or watermarks"
    ])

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

    content = _prepare_message_content(prompt, reference_images)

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


def generate_segment(
    description: str,
    segment_id: str = "segment",
    art_style: str = "manhwa",
    color_palette: str = "vibrant",
    shot_type: str = "medium",
    mood: str = "neutral",
    height_hint: str = "standard",
    canvas_width: int = 800,
    characters: Optional[List[str]] = None,
    reference_images: Optional[List[str]] = None,
    model: str = "easy",
    output_dir: str = "assets/chapters",
    api_key: Optional[str] = None,
    api_base: Optional[str] = None,
    save_metadata: bool = True,
    on_progress: Optional[Callable[[str], None]] = None,
    has_scene_continuity: bool = False,
    reference_guide: Optional[str] = None
) -> ImageGenerationResult:
    """
    Generate a single webtoon segment image.

    Args:
        description: Visual description of the segment
        segment_id: ID for naming output file
        art_style: Art style (manhwa, manga, anime, etc.)
        color_palette: Color palette (vibrant, muted, pastel, etc.)
        shot_type: Shot type (close_up, medium, wide, etc.)
        mood: Mood/atmosphere
        height_hint: Height (short, standard, tall, dramatic)
        canvas_width: Canvas width in pixels
        characters: List of character descriptions
        reference_images: Reference image paths/URLs
        model: Model (easy or hard)
        output_dir: Output directory
        api_key: API key (defaults to env var)
        api_base: API base URL (defaults to env var)
        save_metadata: Whether to save metadata JSON
        on_progress: Callback for progress updates
        has_scene_continuity: Whether previous scene images are included (triggers continuity prompt)
        reference_guide: Detailed description of each reference image for the prompt

    Returns:
        ImageGenerationResult with success status and paths
    """
    api_key = api_key or os.getenv("NANO_BANANA_API_KEY")
    api_base = api_base or os.getenv("NANO_BANANA_API_BASE", DEFAULT_API_BASE)

    if not api_key:
        return ImageGenerationResult(
            success=False,
            segment_id=segment_id,
            error="API key required"
        )

    try:
        if on_progress:
            on_progress(f"Building prompt for {segment_id}")

        # Check for canvas template
        canvas_path = _get_canvas_template_path(height_hint)
        use_canvas = canvas_path is not None

        # Build prompt
        prompt = _build_webtoon_prompt(
            description=description,
            art_style=art_style,
            color_palette=color_palette,
            shot_type=shot_type,
            mood=mood,
            height_hint=height_hint,
            canvas_width=canvas_width,
            characters=characters,
            use_canvas_template=use_canvas,
            has_scene_continuity=has_scene_continuity,
            reference_guide=reference_guide
        )

        # Build reference images list
        refs = []
        if canvas_path:
            refs.append(canvas_path)
        if reference_images:
            refs.extend(reference_images)

        if on_progress:
            on_progress(f"Calling API for {segment_id}")

        # Call API
        response = _call_api(
            prompt=prompt,
            api_key=api_key,
            api_base=api_base,
            model=model,
            reference_images=refs if refs else None
        )

        # Extract image
        image_content = _extract_image_content(response)
        if not image_content:
            return ImageGenerationResult(
                success=False,
                segment_id=segment_id,
                error="No image content in response"
            )

        if on_progress:
            on_progress(f"Saving image for {segment_id}")

        # Setup output paths
        output_dir_path = Path(output_dir)
        raw_dir = output_dir_path / "raw"
        metadata_dir = output_dir_path / "metadata"
        output_dir_path.mkdir(parents=True, exist_ok=True)
        raw_dir.mkdir(parents=True, exist_ok=True)

        output_path = str(output_dir_path / f"{segment_id}.jpg")
        raw_path = str(raw_dir / f"{segment_id}.jpg")

        # Save raw image
        _save_image(image_content, raw_path)

        # Copy and resize
        target_height = HEIGHT_MAP.get(height_hint, 600)
        shutil.copy(raw_path, output_path)
        _resize_image(output_path, canvas_width, target_height)

        # Build result
        result = ImageGenerationResult(
            success=True,
            segment_id=segment_id,
            timestamp=datetime.datetime.now().isoformat(),
            input_params={
                "description": description,
                "art_style": art_style,
                "color_palette": color_palette,
                "shot_type": shot_type,
                "mood": mood,
                "height_hint": height_hint,
                "canvas_width": canvas_width,
                "characters": characters,
                "reference_images": reference_images,
                "model": model
            },
            prompt=prompt,
            output_path=output_path,
            raw_path=raw_path,
            dimensions={"width": canvas_width, "height": target_height},
            model_used=_map_model(model),
            usage=response.get("usage", {})
        )

        # Save metadata
        if save_metadata:
            metadata_dir.mkdir(parents=True, exist_ok=True)
            result.save_metadata(metadata_dir / f"{segment_id}.json")

        return result

    except Exception as e:
        return ImageGenerationResult(
            success=False,
            segment_id=segment_id,
            timestamp=datetime.datetime.now().isoformat(),
            error=str(e)
        )


@dataclass
class SegmentReferenceContext:
    """Context for building segment references."""
    reference_images: List[str]
    reference_guide: Optional[str]
    has_scene_continuity: bool


def build_segment_references(
    webtoon_path: Path,
    segment: Dict[str, Any],
    scene_id: str,
    location_id: Optional[str],
    characters: List[Dict[str, Any]],
    previous_segments: Optional[List[tuple]] = None,
    max_scene_refs: int = 5,
    max_char_refs: int = 3,
    max_total_refs: int = 10
) -> SegmentReferenceContext:
    """
    Build reference images list with smart prioritization for a segment.

    Priority order:
    1. Location reference (environmental context)
    2. Previous scene images (for clothing/appearance continuity)
    3. Character reference sheets (for face/identity)

    Args:
        webtoon_path: Path to webtoon.json
        segment: Segment data dict
        scene_id: Current scene ID
        location_id: Location ID for this scene
        characters: List of character dicts from webtoon
        previous_segments: List of (ImageGenerationResult, segment_dict) tuples from same scene
        max_scene_refs: Max number of previous scene images to include
        max_char_refs: Max number of character refs per segment
        max_total_refs: Max total reference images

    Returns:
        SegmentReferenceContext with reference_images, reference_guide, and has_scene_continuity
    """
    reference_images = []
    reference_guide_parts = []
    segment_chars = segment.get("characters", [])
    img_index = 1

    # 1. Location reference (environmental context)
    location_ref = None
    if location_id:
        for ext in [".jpg", ".png"]:
            loc_path = webtoon_path.parent / "assets" / "locations" / f"{location_id}{ext}"
            if loc_path.exists():
                location_ref = str(loc_path)
                break

    if location_ref:
        reference_images.append(location_ref)
        reference_guide_parts.append(f"Image {img_index}: Location/background reference for {location_id}")
        img_index += 1

    # 2. Previous scene images for continuity (HIGHEST priority after location)
    # Only use segments that contain at least one character from current segment
    scene_continuity_refs = []
    current_chars = set(segment_chars)

    if previous_segments:
        for prev_result, prev_segment in reversed(previous_segments[-max_scene_refs:]):
            if prev_result.success and prev_result.output_path:
                if Path(prev_result.output_path).exists():
                    prev_chars = set(prev_segment.get("characters", []))
                    # Only add if there's character overlap (for clothing reference)
                    # or if current segment has no characters (just use for scene context)
                    if current_chars & prev_chars or not current_chars:
                        matching_chars = list(current_chars & prev_chars) if current_chars else []
                        scene_continuity_refs.append((prev_result.output_path, prev_segment, matching_chars))

    has_scene_continuity = len(scene_continuity_refs) > 0

    # Track which characters already have scene continuity references
    # These characters should NOT get separate character sheet refs (to avoid duplication)
    chars_with_scene_refs = set()

    # Add scene continuity images (high priority)
    for ref_path, prev_seg, matching_chars in scene_continuity_refs:
        reference_images.append(ref_path)
        ref_seg_id = Path(ref_path).stem
        if matching_chars:
            char_hint = ", ".join(matching_chars)
            reference_guide_parts.append(
                f"Image {img_index}: Previous scene ({ref_seg_id}) - USE FOR {char_hint} CLOTHING/APPEARANCE"
            )
            # Mark these characters as already having visual references
            chars_with_scene_refs.update(matching_chars)
        else:
            reference_guide_parts.append(
                f"Image {img_index}: Previous scene ({ref_seg_id}) - Scene context reference"
            )
        img_index += 1

    # 3. Character references - ONLY for characters NOT already shown in scene continuity refs
    # This prevents the AI from seeing the same character twice and drawing duplicates
    char_names = {c["id"]: c["name"] for c in characters}
    for char_id in segment_chars[:max_char_refs]:
        # Skip if this character already appears in a previous scene image
        if char_id in chars_with_scene_refs:
            continue

        for ext in [".jpg", ".png"]:
            char_path = webtoon_path.parent / "assets" / "characters" / f"{char_id}{ext}"
            if char_path.exists():
                reference_images.append(str(char_path))
                char_name = char_names.get(char_id, char_id)
                reference_guide_parts.append(
                    f"Image {img_index}: Character reference for {char_name} - USE FOR FACE/IDENTITY ONLY, NOT CLOTHING"
                )
                img_index += 1
                break

    # Limit to max references
    reference_images = reference_images[:max_total_refs]
    reference_guide = " | ".join(reference_guide_parts) if reference_guide_parts else None

    return SegmentReferenceContext(
        reference_images=reference_images,
        reference_guide=reference_guide,
        has_scene_continuity=has_scene_continuity
    )


def _find_previous_segments_in_scene(
    webtoon_path: Path,
    chapter_number: int,
    scene_id: str,
    target_segment_id: str
) -> List[tuple]:
    """
    Find all segments in the same scene that come before the target segment.

    Returns list of (ImageGenerationResult-like, segment_dict) tuples for segments
    that have already been generated (have images on disk).
    """
    webtoon = json.loads(webtoon_path.read_text())

    # Find chapter and scene
    chapter = None
    for ch in webtoon["chapters"]:
        if ch["number"] == chapter_number:
            chapter = ch
            break

    if not chapter:
        return []

    scene = None
    for s in chapter["scenes"]:
        if s["id"] == scene_id:
            scene = s
            break

    if not scene:
        return []

    # Find segments before target
    previous_segments = []
    output_dir = webtoon_path.parent / "assets" / "chapters" / f"ch{chapter_number}"

    for segment in scene["segments"]:
        if segment["id"] == target_segment_id:
            break

        # Check if image exists
        for ext in [".jpg", ".png"]:
            img_path = output_dir / f"{segment['id']}{ext}"
            if img_path.exists():
                # Create a minimal result-like object
                result = ImageGenerationResult(
                    success=True,
                    segment_id=segment["id"],
                    output_path=str(img_path)
                )
                previous_segments.append((result, segment))
                break

    return previous_segments


def regenerate_segment(
    webtoon_path: str,
    segment_id: str,
    model: str = "hard",
    on_progress: Optional[Callable[[str], None]] = None
) -> ImageGenerationResult:
    """
    Regenerate a single segment with full reference context from the webtoon.

    This function automatically:
    - Finds the segment in the webtoon.json
    - Builds references from location, previous scene segments, and character sheets
    - Uses the same priority logic as generate_chapter

    Args:
        webtoon_path: Path to webtoon.json
        segment_id: ID of segment to regenerate (e.g., "ch5_s3_seg02")
        model: Model (easy or hard)
        on_progress: Callback for progress updates

    Returns:
        ImageGenerationResult with success status and paths
    """
    webtoon_path = Path(webtoon_path)
    webtoon = json.loads(webtoon_path.read_text())

    # Parse segment_id to find chapter/scene
    # Expected format: ch{N}_s{M}_seg{XX}
    import re
    match = re.match(r'ch(\d+)_s(\d+)_seg\d+', segment_id)
    if not match:
        return ImageGenerationResult(
            success=False,
            segment_id=segment_id,
            error=f"Invalid segment ID format: {segment_id}. Expected ch{{N}}_s{{M}}_seg{{XX}}"
        )

    chapter_num = int(match.group(1))
    scene_num = int(match.group(2))
    scene_id = f"ch{chapter_num}_s{scene_num}"

    # Find chapter
    chapter = None
    for ch in webtoon["chapters"]:
        if ch["number"] == chapter_num:
            chapter = ch
            break

    if not chapter:
        return ImageGenerationResult(
            success=False,
            segment_id=segment_id,
            error=f"Chapter {chapter_num} not found"
        )

    # Find scene
    scene = None
    for s in chapter["scenes"]:
        if s["id"] == scene_id:
            scene = s
            break

    if not scene:
        return ImageGenerationResult(
            success=False,
            segment_id=segment_id,
            error=f"Scene {scene_id} not found"
        )

    # Find segment
    segment = None
    for seg in scene["segments"]:
        if seg["id"] == segment_id:
            segment = seg
            break

    if not segment:
        return ImageGenerationResult(
            success=False,
            segment_id=segment_id,
            error=f"Segment {segment_id} not found"
        )

    if on_progress:
        on_progress(f"Building references for {segment_id}")

    # Find previous segments in this scene
    previous_segments = _find_previous_segments_in_scene(
        webtoon_path, chapter_num, scene_id, segment_id
    )

    # Build references using shared function
    ref_context = build_segment_references(
        webtoon_path=webtoon_path,
        segment=segment,
        scene_id=scene_id,
        location_id=scene.get("location_id"),
        characters=webtoon.get("characters", []),
        previous_segments=previous_segments
    )

    if on_progress:
        on_progress(f"Found {len(ref_context.reference_images)} references, continuity={ref_context.has_scene_continuity}")

    # Setup output directory
    output_dir = webtoon_path.parent / "assets" / "chapters" / f"ch{chapter_num}"

    # Generate segment
    return generate_segment(
        description=segment["description"],
        segment_id=segment_id,
        art_style=webtoon["style"]["art_style"],
        color_palette=webtoon["style"].get("color_palette", "vibrant"),
        shot_type=segment["shot_type"],
        mood=segment["mood"],
        height_hint=segment["height_hint"],
        reference_images=ref_context.reference_images if ref_context.reference_images else None,
        model=model,
        output_dir=str(output_dir),
        save_metadata=True,
        on_progress=on_progress,
        has_scene_continuity=ref_context.has_scene_continuity,
        reference_guide=ref_context.reference_guide
    )


def _ensure_chapter_locations(
    webtoon_path: Path,
    webtoon: Dict[str, Any],
    chapter: Dict[str, Any],
    model: str = "hard",
    on_progress: Optional[Callable[[int, int, str], None]] = None
) -> List[str]:
    """
    Ensure all locations used in a chapter have generated images.

    Automatically generates missing location images before chapter generation begins.

    Args:
        webtoon_path: Path to webtoon.json
        webtoon: Parsed webtoon data
        chapter: Chapter data dict
        model: Model to use for generation
        on_progress: Optional progress callback

    Returns:
        List of location IDs that were generated
    """
    # Import here to avoid circular imports
    from capabilities.location_generator import generate_location

    locations_dir = webtoon_path.parent / "assets" / "locations"
    locations_dir.mkdir(parents=True, exist_ok=True)

    # Build location lookup
    location_lookup = {loc["id"]: loc for loc in webtoon.get("locations", [])}

    # Find all unique location IDs used in this chapter
    chapter_location_ids = set()
    for scene in chapter.get("scenes", []):
        loc_id = scene.get("location_id")
        if loc_id:
            chapter_location_ids.add(loc_id)

    # Check which locations are missing images
    missing_locations = []
    for loc_id in chapter_location_ids:
        has_image = False
        for ext in [".jpg", ".png"]:
            if (locations_dir / f"{loc_id}{ext}").exists():
                has_image = True
                break
        if not has_image and loc_id in location_lookup:
            missing_locations.append(loc_id)

    # Generate missing location images
    generated = []
    for i, loc_id in enumerate(missing_locations):
        loc_data = location_lookup[loc_id]

        if on_progress:
            on_progress(0, 0, f"Generating missing location: {loc_data['name']}")

        result = generate_location(
            name=loc_data["name"],
            description=loc_data["description"],
            location_id=loc_id,
            art_style=webtoon["style"]["art_style"],
            model=model,
            output_dir=str(locations_dir)
        )

        if result.success:
            generated.append(loc_id)

        time.sleep(1)  # Rate limiting

    return generated


def generate_chapter(
    webtoon_path: str,
    chapter_number: int = 1,
    model: str = "hard",
    on_progress: Optional[Callable[[int, int, str], None]] = None,
    on_segment_complete: Optional[Callable[[ImageGenerationResult], None]] = None,
    auto_generate_locations: bool = True
) -> ChapterGenerationResult:
    """
    Generate all segments for a chapter.

    Args:
        webtoon_path: Path to webtoon.json
        chapter_number: Chapter number to generate
        model: Model (easy or hard)
        on_progress: Callback(current, total, message) for progress updates
        on_segment_complete: Callback(result) when each segment completes
        auto_generate_locations: If True, automatically generate missing location images

    Returns:
        ChapterGenerationResult with all segment results
    """
    webtoon_path = Path(webtoon_path)
    webtoon = json.loads(webtoon_path.read_text())

    # Find chapter
    chapter = None
    for ch in webtoon["chapters"]:
        if ch["number"] == chapter_number:
            chapter = ch
            break

    if not chapter:
        return ChapterGenerationResult(
            success=False,
            chapter_id="",
            chapter_number=chapter_number,
            title="",
            model=model,
            started_at=datetime.datetime.now().isoformat()
        )

    # Auto-generate missing location images
    if auto_generate_locations:
        generated_locations = _ensure_chapter_locations(
            webtoon_path=webtoon_path,
            webtoon=webtoon,
            chapter=chapter,
            model=model,
            on_progress=on_progress
        )
        if generated_locations and on_progress:
            on_progress(0, 0, f"Generated {len(generated_locations)} missing location(s)")

    # Setup directories
    output_dir = webtoon_path.parent / "assets" / "chapters" / f"ch{chapter_number}"
    metadata_dir = output_dir / "metadata"
    output_dir.mkdir(parents=True, exist_ok=True)
    metadata_dir.mkdir(parents=True, exist_ok=True)

    # Count segments
    total_segments = sum(len(scene["segments"]) for scene in chapter["scenes"])

    result = ChapterGenerationResult(
        success=True,
        chapter_id=chapter["id"],
        chapter_number=chapter_number,
        title=chapter["title"],
        model=model,
        started_at=datetime.datetime.now().isoformat(),
        total_segments=total_segments,
        output_dir=str(output_dir),
        metadata_dir=str(metadata_dir)
    )

    start_time = time.time()
    segment_count = 0

    for scene in chapter["scenes"]:
        scene_id = scene["id"]
        location_id = scene.get("location_id")

        scene_meta = {
            "scene_id": scene_id,
            "title": scene.get("title"),
            "location_id": location_id,
            "segments": []
        }
        scene_results = []  # List of (result, segment_data) tuples for character tracking

        for segment in scene["segments"]:
            segment_count += 1

            if on_progress:
                on_progress(segment_count, total_segments, f"Generating {segment['id']}")

            # Build references using shared function
            ref_context = build_segment_references(
                webtoon_path=webtoon_path,
                segment=segment,
                scene_id=scene_id,
                location_id=location_id,
                characters=webtoon.get("characters", []),
                previous_segments=scene_results
            )

            # Generate segment
            seg_result = generate_segment(
                description=segment["description"],
                segment_id=segment["id"],
                art_style=webtoon["style"]["art_style"],
                color_palette=webtoon["style"].get("color_palette", "vibrant"),
                shot_type=segment["shot_type"],
                mood=segment["mood"],
                height_hint=segment["height_hint"],
                reference_images=ref_context.reference_images if ref_context.reference_images else None,
                model=model,
                output_dir=str(output_dir),
                save_metadata=True,
                has_scene_continuity=ref_context.has_scene_continuity,
                reference_guide=ref_context.reference_guide
            )

            scene_results.append((seg_result, segment))  # Store tuple of (result, segment_data)
            scene_meta["segments"].append(seg_result.to_dict())

            if seg_result.success:
                result.successful_segments += 1
            else:
                result.failed_segments += 1

            if on_segment_complete:
                on_segment_complete(seg_result)

            time.sleep(1)  # Rate limiting

        result.scenes.append(scene_meta)

    # Finalize
    result.completed_at = datetime.datetime.now().isoformat()
    result.duration_seconds = time.time() - start_time
    result.success = result.failed_segments == 0

    # Save chapter metadata
    chapter_meta_path = metadata_dir / f"chapter_{chapter_number}_metadata.json"
    with open(chapter_meta_path, "w") as f:
        json.dump(result.to_dict(), f, indent=2)

    return result
