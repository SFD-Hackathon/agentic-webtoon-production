"""
Capabilities layer - Core reusable modules for webtoon generation.

This layer provides Python APIs that can be called from:
- CLI skills (skills/)
- Web UI
- API endpoints
- Other Python code

Usage:
    from capabilities.image_generator import generate_segment, generate_chapter
    from capabilities.character_generator import generate_character
    from capabilities.location_generator import generate_location
    from capabilities.story_generator import generate_webtoon, StoryGenerator
"""

from capabilities.image_generator import (
    generate_segment,
    generate_chapter,
    regenerate_segment,
    build_segment_references,
    ImageGenerationResult,
    ChapterGenerationResult,
    SegmentReferenceContext,
)
from capabilities.character_generator import (
    generate_character,
    generate_characters_batch,
    CharacterGenerationResult,
)
from capabilities.location_generator import (
    generate_location,
    generate_locations_batch,
    LocationGenerationResult,
)
from capabilities.story_generator import (
    generate_webtoon,
    StoryGenerator,
    StoryGenerationResult,
)
from capabilities.segment_finetuner import (
    finetune_segment,
    finetune_batch,
    FinetuneResult,
)

__all__ = [
    # Image generation
    "generate_segment",
    "generate_chapter",
    "regenerate_segment",
    "build_segment_references",
    "ImageGenerationResult",
    "ChapterGenerationResult",
    "SegmentReferenceContext",
    # Character generation
    "generate_character",
    "generate_characters_batch",
    "CharacterGenerationResult",
    # Location generation
    "generate_location",
    "generate_locations_batch",
    "LocationGenerationResult",
    # Story generation
    "generate_webtoon",
    "StoryGenerator",
    "StoryGenerationResult",
    # Segment fine-tuning
    "finetune_segment",
    "finetune_batch",
    "FinetuneResult",
]
