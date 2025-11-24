"""
Pydantic models for vertical scroll webtoon format.

Designed for LLM structured output generation.
Use `Model.model_json_schema()` to get JSON schema for LLM prompts.
"""

from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field, HttpUrl


# =============================================================================
# Enums
# =============================================================================

class SegmentType(str, Enum):
    """Type of segment in vertical scroll webtoon."""
    ESTABLISHING = "establishing"      # Wide shot, location intro
    DIALOGUE = "dialogue"              # Character conversation
    ACTION = "action"                  # Movement, fighting, activity
    REACTION = "reaction"              # Character emotional response
    REVEAL = "reveal"                  # Dramatic reveal (use tall height)
    TRANSITION = "transition"          # Scene change, time skip
    NARRATION = "narration"            # Text-heavy narration box
    FLASHBACK = "flashback"            # Memory or past event
    INTERNAL = "internal"              # Character thoughts
    SFX = "sfx"                        # Sound effect focused


class ScrollPacing(str, Enum):
    """Pacing hint for scroll experience."""
    QUICK = "quick"           # Fast reading, small segments
    NORMAL = "normal"         # Standard pacing
    SLOW = "slow"             # Give reader time to absorb
    DRAMATIC = "dramatic"     # Build tension, use whitespace
    PAUSE = "pause"           # Full stop moment


class Mood(str, Enum):
    """Emotional tone of segment/scene."""
    NEUTRAL = "neutral"
    HAPPY = "happy"
    SAD = "sad"
    TENSE = "tense"
    ROMANTIC = "romantic"
    COMEDIC = "comedic"
    MYSTERIOUS = "mysterious"
    ACTION = "action"
    HORROR = "horror"
    MELANCHOLIC = "melancholic"


class ShotType(str, Enum):
    """Camera/framing for the segment."""
    EXTREME_CLOSE_UP = "extreme_close_up"  # Eyes, hands, details
    CLOSE_UP = "close_up"                   # Face, head and shoulders
    MEDIUM = "medium"                       # Waist up
    MEDIUM_WIDE = "medium_wide"             # Full body with some environment
    WIDE = "wide"                           # Full scene, multiple characters
    EXTREME_WIDE = "extreme_wide"           # Landscape, establishing
    OVER_SHOULDER = "over_shoulder"         # POV conversation
    BIRDS_EYE = "birds_eye"                 # Top-down view
    WORMS_EYE = "worms_eye"                 # Looking up


class ArtStyle(str, Enum):
    """Art style for the webtoon."""
    MANHWA = "manhwa"           # Korean webtoon style
    MANGA = "manga"             # Japanese manga style
    ANIME = "anime"             # Anime-influenced
    WESTERN = "western"         # Western comics style
    REALISTIC = "realistic"     # Semi-realistic
    CHIBI = "chibi"             # Super-deformed cute
    SKETCH = "sketch"           # Sketchy, loose lines


class ColorPalette(str, Enum):
    """Color scheme for the webtoon."""
    VIBRANT = "vibrant"         # Bright, saturated colors
    MUTED = "muted"             # Desaturated, soft
    PASTEL = "pastel"           # Light, soft colors
    MONOCHROME = "monochrome"   # Black and white with grays
    SEPIA = "sepia"             # Warm brown tones
    COOL = "cool"               # Blue/green dominated
    WARM = "warm"               # Red/orange/yellow dominated


# =============================================================================
# Sub-models
# =============================================================================

class Dialogue(BaseModel):
    """Single dialogue entry."""
    character_id: str = Field(..., description="ID of speaking character")
    text: str = Field(..., description="Dialogue text")
    style: Optional[str] = Field(None, description="Speech style: normal, whisper, shout, thought")


class Asset(BaseModel):
    """Generated or referenced asset."""
    id: str = Field(..., description="Unique asset identifier")
    kind: str = Field(..., description="Asset type: image, video, audio")
    prompt: Optional[str] = Field(None, description="Generation prompt used")
    url: Optional[HttpUrl] = Field(None, description="Public URL after upload")
    local_path: Optional[str] = Field(None, description="Local file path")
    metadata: Optional[dict] = Field(default_factory=dict)


class Style(BaseModel):
    """Global art style configuration."""
    art_style: ArtStyle = Field(default=ArtStyle.MANHWA, description="Primary art style")
    color_palette: ColorPalette = Field(default=ColorPalette.VIBRANT, description="Color scheme")
    line_weight: str = Field(default="medium", description="Line thickness: thin, medium, thick")
    shading_style: str = Field(default="cel", description="Shading: cel, soft, dramatic, flat")
    canvas_width: int = Field(default=800, description="Canvas width in pixels")
    background_style: str = Field(default="detailed", description="Background detail level")

    class Config:
        use_enum_values = True


# =============================================================================
# Character
# =============================================================================

class CharacterExpression(BaseModel):
    """Pre-generated character expression."""
    expression: str = Field(..., description="Expression name: neutral, happy, sad, etc.")
    url: Optional[HttpUrl] = Field(None, description="Generated expression image URL")
    prompt: Optional[str] = Field(None, description="Generation prompt")


class Character(BaseModel):
    """Webtoon character definition."""
    id: str = Field(..., description="Unique character ID (snake_case)")
    name: str = Field(..., description="Full display name")
    first_name: Optional[str] = Field(None, description="Character's first/given name")
    last_name: Optional[str] = Field(None, description="Character's last/family name")
    nickname: Optional[str] = Field(None, description="Optional nickname or alias")
    description: str = Field(..., description="Personality, background, role in story")
    visual_traits: str = Field(
        ...,
        description="Detailed visual description: hair, eyes, skin, build, clothing, accessories"
    )
    age: Optional[str] = Field(None, description="Age or age range")
    main: bool = Field(default=False, description="Is this a main character?")
    expressions: list[CharacterExpression] = Field(
        default_factory=list,
        description="Pre-generated expression set"
    )
    url: Optional[HttpUrl] = Field(None, description="Main character portrait URL")
    assets: list[Asset] = Field(default_factory=list)

    def get_prompt_description(self) -> str:
        """Get description optimized for image generation prompts."""
        return f"{self.name}: {self.visual_traits}"

    def get_display_name(self) -> str:
        """Get the best display name (nickname > first_name > name)."""
        return self.nickname or self.first_name or self.name


# =============================================================================
# Location
# =============================================================================

class Location(BaseModel):
    """Recurring location in the webtoon."""
    id: str = Field(..., description="Unique location ID")
    name: str = Field(..., description="Location name")
    description: str = Field(
        ...,
        description="Detailed visual description for consistent rendering"
    )
    time_variants: Optional[list[str]] = Field(
        default_factory=list,
        description="Time of day variants: day, night, sunset, etc."
    )
    url: Optional[HttpUrl] = Field(None, description="Reference image URL")
    assets: list[Asset] = Field(default_factory=list)


# =============================================================================
# Segment (core unit of vertical scroll)
# =============================================================================

class Segment(BaseModel):
    """
    Single visual segment in vertical scroll webtoon.

    This is the core unit - each segment becomes one generated image
    that flows vertically into the next.
    """
    id: str = Field(..., description="Unique segment ID (e.g., ch1_s1_seg01)")
    sequence: int = Field(..., description="Order within scene")

    # Content
    segment_type: SegmentType = Field(..., description="Type of segment")
    description: str = Field(
        ...,
        description="Visual description for image generation. Be specific about composition, poses, expressions."
    )

    # Characters and dialogue
    characters: list[str] = Field(
        default_factory=list,
        description="Character IDs appearing in this segment"
    )
    dialogues: list[Dialogue] = Field(
        default_factory=list,
        description="Dialogue lines (rendered as speech bubbles)"
    )
    narration: Optional[str] = Field(None, description="Narrator text box")
    sfx: Optional[str] = Field(None, description="Sound effect text: CRASH, WHOOSH, etc.")

    # Visual direction
    shot_type: ShotType = Field(default=ShotType.MEDIUM, description="Camera framing")
    mood: Mood = Field(default=Mood.NEUTRAL, description="Emotional tone")

    # Scroll experience
    scroll_pacing: ScrollPacing = Field(
        default=ScrollPacing.NORMAL,
        description="Reading pace hint"
    )
    height_hint: str = Field(
        default="standard",
        description="Height: short (400px), standard (600px), tall (900px), dramatic (1200px)"
    )

    # Location override (if different from scene)
    location_id: Optional[str] = Field(None, description="Location ID if segment-specific")

    # Generated asset
    url: Optional[HttpUrl] = Field(None, description="Generated image URL")
    local_path: Optional[str] = Field(None, description="Local file path")

    class Config:
        use_enum_values = True

    def to_generation_prompt(self, style: Style, characters: dict[str, Character], location: Optional[Location] = None) -> str:
        """Generate image prompt from segment data."""
        parts = []

        # Style prefix
        parts.append(f"{style.art_style} style, {style.color_palette} colors, {style.shading_style} shading")

        # Shot type
        parts.append(f"{self.shot_type.replace('_', ' ')} shot")

        # Main description
        parts.append(self.description)

        # Character details
        for char_id in self.characters:
            if char_id in characters:
                parts.append(f"[{characters[char_id].get_prompt_description()}]")

        # Location
        if location:
            parts.append(f"Setting: {location.description}")

        # Mood
        parts.append(f"{self.mood} mood")

        # Technical
        parts.append(f"vertical webtoon format, {style.canvas_width}px wide")

        return ". ".join(parts)


# =============================================================================
# Scene (group of segments)
# =============================================================================

class Scene(BaseModel):
    """
    Scene containing multiple segments.

    A scene is a continuous sequence in one location/time.
    """
    id: str = Field(..., description="Unique scene ID (e.g., ch1_s1)")
    sequence: int = Field(..., description="Order within chapter")
    title: Optional[str] = Field(None, description="Internal scene title")

    # Context
    location_id: Optional[str] = Field(None, description="Primary location ID")
    time_of_day: Optional[str] = Field(None, description="Time: morning, afternoon, evening, night")
    weather: Optional[str] = Field(None, description="Weather conditions if relevant")

    # Content
    summary: str = Field(..., description="What happens in this scene")
    segments: list[Segment] = Field(default_factory=list, description="Visual segments")

    # Metadata
    mood: Mood = Field(default=Mood.NEUTRAL, description="Overall scene mood")


# =============================================================================
# Chapter
# =============================================================================

class Chapter(BaseModel):
    """Chapter containing multiple scenes."""
    id: str = Field(..., description="Chapter ID (e.g., ch1)")
    number: int = Field(..., description="Chapter number")
    title: str = Field(..., description="Chapter title")
    synopsis: str = Field(..., description="Chapter summary")

    # Content
    scenes: list[Scene] = Field(default_factory=list, description="Scenes in order")

    # Assets
    cover_url: Optional[HttpUrl] = Field(None, description="Chapter cover image")
    assets: list[Asset] = Field(default_factory=list)

    # Status
    status: str = Field(default="draft", description="draft, in_progress, complete")

    def get_all_segments(self) -> list[Segment]:
        """Get all segments in chapter order."""
        segments = []
        for scene in sorted(self.scenes, key=lambda s: s.sequence):
            for segment in sorted(scene.segments, key=lambda seg: seg.sequence):
                segments.append(segment)
        return segments


# =============================================================================
# Webtoon (root model)
# =============================================================================

class Webtoon(BaseModel):
    """
    Root model for vertical scroll webtoon.

    Usage:
        # Load from JSON
        webtoon = Webtoon.model_validate_json(path.read_text())

        # Save to JSON
        path.write_text(webtoon.model_dump_json(indent=2))

        # Get JSON schema for LLM
        schema = Webtoon.model_json_schema()
    """
    id: str = Field(..., description="Unique webtoon ID (snake_case)")
    title: str = Field(..., description="Webtoon title")
    description: str = Field(..., description="Story synopsis")
    premise: str = Field(..., description="One-line premise/logline")

    # Style
    style: Style = Field(default_factory=Style, description="Global art style")

    # Content
    characters: list[Character] = Field(default_factory=list)
    locations: list[Location] = Field(default_factory=list)
    chapters: list[Chapter] = Field(default_factory=list)

    # Assets
    cover_url: Optional[HttpUrl] = Field(None, description="Series cover image")
    assets: list[Asset] = Field(default_factory=list)

    # Metadata
    genre: Optional[str] = Field(None, description="Primary genre")
    tags: list[str] = Field(default_factory=list, description="Content tags")
    target_audience: Optional[str] = Field(None, description="Target demographic")
    estimated_chapters: Optional[int] = Field(None, description="Planned total chapters")

    def get_character(self, character_id: str) -> Optional[Character]:
        """Get character by ID."""
        return next((c for c in self.characters if c.id == character_id), None)

    def get_location(self, location_id: str) -> Optional[Location]:
        """Get location by ID."""
        return next((l for l in self.locations if l.id == location_id), None)

    def get_characters_dict(self) -> dict[str, Character]:
        """Get characters as dict for quick lookup."""
        return {c.id: c for c in self.characters}

    @classmethod
    def get_llm_schema(cls) -> dict:
        """Get JSON schema optimized for LLM structured output."""
        return cls.model_json_schema()


# =============================================================================
# Partial models for LLM generation
# =============================================================================

class ChapterOutline(BaseModel):
    """Simplified chapter for LLM to generate story outline."""
    number: int
    title: str
    synopsis: str
    key_events: list[str] = Field(..., description="3-5 key events in this chapter")


class SceneBreakdown(BaseModel):
    """Scene breakdown for LLM to generate from chapter synopsis."""
    scene_number: int
    location: str
    characters_present: list[str]
    summary: str
    mood: Mood
    segment_count_estimate: int = Field(..., description="Estimated segments needed")


class SegmentGeneration(BaseModel):
    """Segment details for LLM to generate visual description."""
    segment_type: SegmentType
    description: str = Field(..., description="Detailed visual description for image generation")
    shot_type: ShotType
    characters: list[str]
    dialogues: list[Dialogue] = Field(default_factory=list)
    narration: Optional[str] = None
    sfx: Optional[str] = None
    scroll_pacing: ScrollPacing
    height_hint: str
