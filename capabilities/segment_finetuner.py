"""
Segment Fine-tuner Capability

Fine-tune existing segment images by making targeted changes (hair color,
eye color, clothing, etc.) while preserving the overall composition.

Usage:
    from capabilities.segment_finetuner import finetune_segment

    # Fix hair color
    result = finetune_segment(
        image_path="assets/chapters/ch5/ch5_s3_seg02.jpg",
        edit_instruction="Change the woman's hair color from light brown to auburn/copper-red",
        output_path="assets/chapters/ch5/ch5_s3_seg02.jpg"  # overwrite
    )

    # Fix with reference image
    result = finetune_segment(
        image_path="assets/chapters/ch5/ch5_s3_seg02.jpg",
        edit_instruction="Match the woman's hair color to the reference image",
        reference_image="assets/characters/elara_vance.png",
        output_path="assets/chapters/ch5/ch5_s3_seg02.jpg"
    )
"""

import json
import base64
import os
import datetime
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
COMPLEX_MODEL = "gemini-3-pro-image-preview"


@dataclass
class FinetuneResult:
    """Result of segment fine-tuning."""
    success: bool
    input_path: str
    output_path: str = ""
    edit_instruction: str = ""
    timestamp: str = ""
    model_used: str = ""
    backup_path: str = ""
    error: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _load_image_as_base64(image_path: str) -> Optional[str]:
    """Load an image file and return base64 encoded data URL."""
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


def _call_api_with_images(
    prompt: str,
    images: List[str],
    api_key: str,
    api_base: str,
    model: str
) -> Dict:
    """Call the image generation API with one or more reference images."""
    api_endpoint = f"{api_base.rstrip('/')}/v1/chat/completions"

    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Authorization": f"Bearer {api_key}"
    }

    # Build content array with images first, then text
    content = []
    for img_data in images:
        content.append({
            "type": "image_url",
            "image_url": {"url": img_data}
        })
    content.append({
        "type": "text",
        "text": prompt
    })

    payload = {
        "model": model,
        "messages": [
            {
                "role": "user",
                "content": content
            }
        ],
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


def finetune_segment(
    image_path: str,
    edit_instruction: str,
    output_path: Optional[str] = None,
    reference_image: Optional[str] = None,
    preserve_composition: bool = True,
    create_backup: bool = True,
    model: str = "gemini-3-pro-image-preview",
    api_key: Optional[str] = None,
    api_base: Optional[str] = None,
    on_progress: Optional[Callable[[str], None]] = None
) -> FinetuneResult:
    """
    Fine-tune an existing segment image with targeted edits.

    Args:
        image_path: Path to the segment image to edit
        edit_instruction: What to change (e.g., "Change hair color to auburn")
        output_path: Where to save result (defaults to overwriting input)
        reference_image: Optional reference image for matching (e.g., character sheet)
        preserve_composition: Keep overall layout/composition intact
        create_backup: Create backup of original before overwriting
        model: Model to use
        api_key: API key (defaults to env var)
        api_base: API base URL (defaults to env var)
        on_progress: Callback for progress updates

    Returns:
        FinetuneResult with success status and paths
    """
    api_key = api_key or os.getenv("NANO_BANANA_API_KEY")
    api_base = api_base or os.getenv("NANO_BANANA_API_BASE", DEFAULT_API_BASE)

    if not output_path:
        output_path = image_path  # Overwrite original

    result = FinetuneResult(
        success=False,
        input_path=image_path,
        output_path=output_path,
        edit_instruction=edit_instruction,
        timestamp=datetime.datetime.now().isoformat(),
        model_used=model
    )

    if not api_key:
        result.error = "API key required"
        return result

    # Check input exists
    if not Path(image_path).exists():
        result.error = f"Input image not found: {image_path}"
        return result

    try:
        if on_progress:
            on_progress(f"Loading image: {image_path}")

        # Load input image
        input_image_data = _load_image_as_base64(image_path)
        if not input_image_data:
            result.error = f"Could not load input image: {image_path}"
            return result

        # Build images list
        images = [input_image_data]

        # Load reference image if provided
        if reference_image:
            if on_progress:
                on_progress(f"Loading reference: {reference_image}")
            ref_data = _load_image_as_base64(reference_image)
            if ref_data:
                images.append(ref_data)

        # Build prompt
        if on_progress:
            on_progress("Building edit prompt")

        prompt_parts = [
            "Edit the FIRST image with the following changes:",
            f"EDIT: {edit_instruction}",
        ]

        if preserve_composition:
            prompt_parts.append(
                "CRITICAL: Preserve the EXACT same composition, pose, camera angle, "
                "background, lighting, and all other elements. ONLY change what is "
                "specified in the edit instruction. The output should be nearly "
                "identical to the input except for the requested change."
            )

        if reference_image:
            prompt_parts.append(
                "REFERENCE: The SECOND image is a reference. Match the specified "
                "feature (hair color, eye color, etc.) to this reference image."
            )

        prompt_parts.append(
            "OUTPUT: Generate the edited image maintaining the same dimensions "
            "and quality. No text or watermarks."
        )

        prompt = "\n\n".join(prompt_parts)

        # Create backup if needed
        if create_backup and output_path == image_path:
            backup_dir = Path(image_path).parent / "backups"
            backup_dir.mkdir(parents=True, exist_ok=True)
            timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_path = backup_dir / f"{Path(image_path).stem}_{timestamp}{Path(image_path).suffix}"
            shutil.copy2(image_path, backup_path)
            result.backup_path = str(backup_path)
            if on_progress:
                on_progress(f"Created backup: {backup_path}")

        if on_progress:
            on_progress("Calling API for fine-tuning")

        # Call API
        response = _call_api_with_images(
            prompt=prompt,
            images=images,
            api_key=api_key,
            api_base=api_base,
            model=model
        )

        # Extract result
        image_content = _extract_image_content(response)
        if not image_content:
            result.error = "No image content in response"
            return result

        if on_progress:
            on_progress(f"Saving result: {output_path}")

        # Save result
        _save_image(image_content, output_path)

        result.success = True
        return result

    except Exception as e:
        result.error = str(e)
        return result


def finetune_batch(
    edits: List[Dict[str, str]],
    on_progress: Optional[Callable[[int, int, str], None]] = None,
    on_complete: Optional[Callable[[FinetuneResult], None]] = None,
    **kwargs
) -> List[FinetuneResult]:
    """
    Fine-tune multiple segments.

    Args:
        edits: List of dicts with 'image_path', 'edit_instruction', optional 'reference_image'
        on_progress: Callback(current, total, message)
        on_complete: Callback(result) after each edit
        **kwargs: Additional args passed to finetune_segment

    Returns:
        List of FinetuneResult
    """
    results = []
    total = len(edits)

    for i, edit in enumerate(edits):
        if on_progress:
            on_progress(i + 1, total, f"Fine-tuning {edit['image_path']}")

        result = finetune_segment(
            image_path=edit['image_path'],
            edit_instruction=edit['edit_instruction'],
            reference_image=edit.get('reference_image'),
            output_path=edit.get('output_path'),
            **kwargs
        )

        results.append(result)

        if on_complete:
            on_complete(result)

    return results
