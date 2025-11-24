"""
Story Generation Capability

Core module for generating webtoon stories using Gemini structured output.
Can be called from CLI, UI, or API.

Usage:
    from capabilities.story_generator import StoryGenerator, generate_webtoon

    # Generate complete webtoon
    result = await generate_webtoon(
        title="The Last Constellation",
        premise="A struggling art student discovers she can see gods...",
        genre="fantasy romance",
        num_chapters=1
    )

    # Or use the class directly for more control
    generator = StoryGenerator(api_key="...", model="gemini-3-pro-preview")
    characters = await generator.generate_characters(title, premise, genre)
"""

import json
import os
import asyncio
from pathlib import Path
from typing import Optional, Type, List, Callable
from dataclasses import dataclass, field, asdict
from pydantic import BaseModel, Field
from dotenv import load_dotenv
from enum import Enum

# Load environment
load_dotenv()

# Lazy import google.genai
genai = None
types = None


def _init_genai():
    """Initialize Google GenAI client."""
    global genai, types
    if genai is None:
        from google import genai as _genai
        from google.genai import types as _types
        genai = _genai
        types = _types


# =============================================================================
# Enums for structured output
# =============================================================================

class SegmentType(str, Enum):
    ESTABLISHING = "establishing"
    DIALOGUE = "dialogue"
    ACTION = "action"
    REACTION = "reaction"
    REVEAL = "reveal"
    TRANSITION = "transition"
    NARRATION = "narration"
    FLASHBACK = "flashback"
    INTERNAL = "internal"
    SFX = "sfx"


class Mood(str, Enum):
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
    EXTREME_CLOSE_UP = "extreme_close_up"
    CLOSE_UP = "close_up"
    MEDIUM = "medium"
    MEDIUM_WIDE = "medium_wide"
    WIDE = "wide"
    EXTREME_WIDE = "extreme_wide"
    OVER_SHOULDER = "over_shoulder"
    BIRDS_EYE = "birds_eye"
    WORMS_EYE = "worms_eye"


class ArtStyle(str, Enum):
    MANHWA = "manhwa"
    MANGA = "manga"
    ANIME = "anime"
    WESTERN = "western"
    REALISTIC = "realistic"


class ColorPalette(str, Enum):
    VIBRANT = "vibrant"
    MUTED = "muted"
    PASTEL = "pastel"
    MONOCHROME = "monochrome"
    COOL = "cool"
    WARM = "warm"


# =============================================================================
# Pydantic models for Gemini structured output
# =============================================================================

class GenDialogue(BaseModel):
    """Dialogue for generation."""
    character_id: str
    text: str


class GenStyle(BaseModel):
    """Style for generation."""
    art_style: ArtStyle = ArtStyle.MANHWA
    color_palette: ColorPalette = ColorPalette.VIBRANT
    line_weight: str = "medium"
    shading_style: str = "cel"
    canvas_width: int = 800
    background_style: str = "detailed"


class GenCharacter(BaseModel):
    """Character for generation.

    Supports user-provided characters with reference images for visual consistency.
    When reference_image is provided, the character's appearance will be based on
    the image during segment generation.
    """
    id: str
    name: str
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    nickname: Optional[str] = None
    description: str
    visual_traits: str
    age: Optional[str] = None
    main: bool = False
    # User-provided reference image path or URL
    reference_image: Optional[str] = None
    # Whether this character was provided by user (vs AI-generated)
    user_provided: bool = False


class GenLocation(BaseModel):
    """Location for generation."""
    id: str
    name: str
    description: str


class GenSegment(BaseModel):
    """Segment for generation."""
    id: str
    sequence: int
    segment_type: SegmentType
    description: str
    characters: List[str] = Field(default_factory=list)
    dialogues: List[GenDialogue] = Field(default_factory=list)
    narration: Optional[str] = None
    sfx: Optional[str] = None
    shot_type: ShotType = ShotType.MEDIUM
    mood: Mood = Mood.NEUTRAL
    height_hint: str = "standard"


class GenScene(BaseModel):
    """Scene for generation."""
    id: str
    sequence: int
    title: Optional[str] = None
    location_id: Optional[str] = None
    time_of_day: Optional[str] = None
    summary: str
    mood: Mood = Mood.NEUTRAL
    segments: List[GenSegment] = Field(default_factory=list)


class GenChapter(BaseModel):
    """Chapter for generation."""
    id: str
    number: int
    title: str
    synopsis: str
    scenes: List[GenScene] = Field(default_factory=list)
    status: str = "draft"


class GenWebtoon(BaseModel):
    """Webtoon for generation."""
    id: str
    title: str
    description: str
    premise: str
    style: GenStyle = Field(default_factory=GenStyle)
    characters: List[GenCharacter] = Field(default_factory=list)
    locations: List[GenLocation] = Field(default_factory=list)
    chapters: List[GenChapter] = Field(default_factory=list)
    genre: Optional[str] = None
    tags: List[str] = Field(default_factory=list)


# =============================================================================
# Result dataclasses
# =============================================================================

@dataclass
class StoryGenerationResult:
    """Result of story generation."""
    success: bool
    webtoon_id: str = ""
    title: str = ""
    output_path: str = ""
    num_characters: int = 0
    num_locations: int = 0
    num_chapters: int = 0
    num_scenes: int = 0
    num_segments: int = 0
    webtoon_data: dict = field(default_factory=dict)
    error: str = ""

    def to_dict(self):
        return asdict(self)


# =============================================================================
# Story Generator Class
# =============================================================================

class StoryGenerator:
    """Generate webtoon stories using Gemini structured output."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "gemini-3-pro-preview",
        on_progress: Optional[Callable[[str], None]] = None
    ):
        _init_genai()
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        self.model = model
        self.on_progress = on_progress
        self.client = None

        if self.api_key:
            self.client = genai.Client(api_key=self.api_key)

    def _log(self, message: str):
        """Log progress message."""
        if self.on_progress:
            self.on_progress(message)

    async def _generate_structured_output(
        self,
        system_prompt: str,
        user_prompt: str,
        response_schema: Type[BaseModel]
    ) -> BaseModel:
        """Generate structured output using Gemini."""
        if not self.client:
            raise ValueError("API key required")

        full_prompt = f"{system_prompt}\n\n{user_prompt}"

        response = await asyncio.to_thread(
            lambda: self.client.models.generate_content(
                model=self.model,
                contents=full_prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=response_schema,
                ),
            )
        )

        return response_schema.model_validate_json(response.text)

    async def generate_characters(
        self,
        title: str,
        premise: str,
        genre: str,
        provided_characters: Optional[List[GenCharacter]] = None
    ) -> List[GenCharacter]:
        """Generate characters for the webtoon.

        Args:
            title: Webtoon title
            premise: Story premise
            genre: Genre
            provided_characters: Optional list of user-provided characters to include.
                                 These will be incorporated into the story.

        Returns:
            List of characters (user-provided + AI-generated supporting cast)
        """
        # If user provided characters, generate additional supporting cast around them
        if provided_characters:
            return await self._generate_supporting_characters(
                title, premise, genre, provided_characters
            )

        # Standard generation when no characters provided
        class CharacterList(BaseModel):
            characters: List[GenCharacter]

        system_prompt = """You are an expert webtoon character designer.
Create detailed, visually distinctive characters with rich backstories.
Focus on visual_traits that are specific enough for AI image generation."""

        user_prompt = f"""Create 3-4 main characters for this webtoon:

Title: {title}
Premise: {premise}
Genre: {genre}

For each character provide:
- id: Unique ID (snake_case based on full name, e.g., "hana_lee", "elara_vance")
- name: Full display name (e.g., "Elara Vance", "Altair (The Void Walker)")
- first_name: Character's first/given name (e.g., "Elara", "Altair")
- last_name: Character's last/family name if applicable (e.g., "Vance"), null if none
- nickname: Optional alias or title if any (e.g., "The Void Walker"), null if none
- description: Detailed description (personality, background, role)
- visual_traits: VERY detailed visual description (hair color/style, eye color, skin tone, typical clothing, distinguishing features)
- age: Age or age range
- main: true ONLY for protagonist and love interest (typically 2 characters), false for supporting characters"""

        self._log("Generating characters...")
        result = await self._generate_structured_output(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            response_schema=CharacterList
        )
        self._log(f"Created {len(result.characters)} characters")
        return result.characters

    async def _generate_supporting_characters(
        self,
        title: str,
        premise: str,
        genre: str,
        provided_characters: List[GenCharacter]
    ) -> List[GenCharacter]:
        """Generate supporting characters to complement user-provided characters."""

        # Build character info for prompt
        provided_info = []
        for c in provided_characters:
            char_desc = f"- {c.name} ({c.id}): {c.description}"
            if c.visual_traits:
                char_desc += f"\n  Visual: {c.visual_traits}"
            if c.main:
                char_desc += " [MAIN CHARACTER]"
            provided_info.append(char_desc)

        provided_str = "\n".join(provided_info)

        # Count how many main characters we have
        main_count = sum(1 for c in provided_characters if c.main)
        need_main = max(0, 2 - main_count)  # Typically want 2 mains (protagonist + love interest)

        class SupportingCharacterList(BaseModel):
            characters: List[GenCharacter]

        system_prompt = """You are an expert webtoon character designer.
Create detailed, visually distinctive supporting characters that complement existing characters.
Focus on visual_traits that are specific enough for AI image generation.
IMPORTANT: Do NOT recreate or modify the provided characters - only create NEW supporting characters."""

        user_prompt = f"""Create supporting characters for this webtoon that complement the existing characters:

Title: {title}
Premise: {premise}
Genre: {genre}

EXISTING CHARACTERS (DO NOT RECREATE):
{provided_str}

Generate 1-3 NEW supporting characters that:
- Complement and interact well with existing characters
- Fill story roles not covered by existing characters
- Have distinct visual appearances from existing characters
{"- Include " + str(need_main) + " character(s) that could be protagonist/love interest if the provided characters don't fill those roles" if need_main > 0 else ""}

For each NEW character provide:
- id: Unique ID (snake_case based on full name)
- name: Full display name
- first_name, last_name, nickname as appropriate
- description: Personality, background, role in story
- visual_traits: VERY detailed visual description
- age: Age or age range
- main: {f"true for up to {need_main} character(s) if needed as protagonist/love interest" if need_main > 0 else "false for all (main characters already provided)"}"""

        self._log(f"Generating supporting characters for {len(provided_characters)} provided characters...")
        result = await self._generate_structured_output(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            response_schema=SupportingCharacterList
        )

        # Combine provided + generated characters
        all_characters = list(provided_characters) + result.characters
        self._log(f"Total characters: {len(all_characters)} ({len(provided_characters)} provided + {len(result.characters)} generated)")
        return all_characters

    async def generate_locations(
        self,
        title: str,
        premise: str,
        genre: str
    ) -> List[GenLocation]:
        """Generate locations for the webtoon."""
        class LocationList(BaseModel):
            locations: List[GenLocation]

        system_prompt = """You are an expert webtoon environment designer.
Create detailed, atmospheric locations for visual storytelling."""

        user_prompt = f"""Create 3-4 key locations for this webtoon:

Title: {title}
Premise: {premise}
Genre: {genre}

For each location provide:
- Unique ID (snake_case)
- Name
- Detailed visual description for consistent rendering"""

        self._log("Generating locations...")
        result = await self._generate_structured_output(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            response_schema=LocationList
        )
        self._log(f"Created {len(result.locations)} locations")
        return result.locations

    async def generate_scene(
        self,
        title: str,
        premise: str,
        genre: str,
        characters: List[GenCharacter],
        locations: List[GenLocation],
        chapter_number: int,
        scene_number: int,
        scene_context: str,
        previous_chapters: Optional[List[dict]] = None,
        global_setting: Optional[str] = None
    ) -> GenScene:
        """Generate a single scene with segments."""

        char_info = ", ".join([f'{c.name} ({c.id})' for c in characters])
        loc_info = ", ".join([f'{l.name} ({l.id})' for l in locations])

        # Build story context from previous chapters
        story_context = ""
        if previous_chapters:
            prev_events = []
            for ch in previous_chapters:
                ch_events = f"Ch{ch.get('number', '?')}: {ch.get('synopsis', 'N/A')}"
                prev_events.append(ch_events)
            story_context = f"\n\nSTORY SO FAR:\n" + "\n".join(prev_events)

        # Add global setting
        setting_context = ""
        if global_setting:
            setting_context = f"\n\nWORLD SETTING:\n{global_setting}"

        system_prompt = """You are an expert webtoon visual director specializing in vertical scroll format.

For each segment, write DETAILED visual descriptions (50-100 words) suitable for AI image generation:
- Specific camera angles and shot types
- Character poses, expressions, and positions
- Lighting, atmosphere, and mood
- Composition details
- Keep descriptions achievable for a single static image (no animations, no multiple moments)

SEGMENT TYPE RULES:
- establishing: ONLY for wide location shots, no close character focus
- dialogue: MUST include at least one dialogue line
- action: Physical movement/activity
- reaction: Emotional response close-up (face focus)
- reveal: Dramatic visual reveal (use tall/dramatic height)
- transition: Scene/time change
- internal: Character's inner thoughts (include narration)

DIALOGUE REQUIREMENTS:
- Include 5-8 dialogue lines per scene minimum
- Use dialogue segments to establish character voice
- Balance visual storytelling with character interaction

Shot types: extreme_close_up, close_up, medium, medium_wide, wide, extreme_wide, over_shoulder, birds_eye, worms_eye
Height hints: short (quick beats), standard (normal), tall (important), dramatic (major reveals)"""

        user_prompt = f"""Create Scene {scene_number} for Chapter {chapter_number}:

Title: {title}
Premise: {premise}
Genre: {genre}{setting_context}{story_context}

Scene Context: {scene_context}

Available Characters: {char_info}
Available Locations: {loc_info}

Generate this scene with:
- Scene ID: "ch{chapter_number}_s{scene_number}"
- Sequence: {scene_number}
- Title (optional)
- Location ID (pick from available)
- Summary of what happens
- Mood
- 6-8 segments

For each segment provide:
- ID format: ch{chapter_number}_s{scene_number}_seg01, ch{chapter_number}_s{scene_number}_seg02, etc.
- sequence (1, 2, 3...)
- segment_type
- description (DETAILED, 50-100 words)
- characters (list of ALL character IDs whose likeness appears in the image - including characters shown in photos, holograms, projections, paintings, memories, or any visual representation - not just physically present characters. This ensures proper reference images are used during generation.)
- shot_type
- mood
- height_hint
- dialogues (optional, list of {{character_id, text}})
- narration (optional string)
- sfx (optional string)

CHARACTER REFERENCE RULES:
- If a character's face/image appears in a photo, hologram, projection, painting, or screen - ADD them to the characters list
- If a character is mentioned but NOT visually shown - do NOT add them
- The characters list determines which reference images are used for AI image generation"""

        return await self._generate_structured_output(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            response_schema=GenScene
        )

    async def generate_chapter(
        self,
        title: str,
        premise: str,
        genre: str,
        characters: List[GenCharacter],
        locations: List[GenLocation],
        chapter_number: int,
        previous_chapters: Optional[List[dict]] = None,
        global_setting: Optional[str] = None
    ) -> GenChapter:
        """Generate a chapter by generating scenes separately.

        Args:
            title: Webtoon title
            premise: Story premise
            genre: Genre
            characters: List of characters
            locations: List of locations
            chapter_number: Chapter number to generate
            previous_chapters: List of previous chapter dicts with 'title', 'synopsis', and optionally scene summaries
            global_setting: Optional global world/story setting context
        """

        class ChapterOutline(BaseModel):
            title: str
            synopsis: str
            scene_contexts: List[str]

        # Build previous chapters context
        prev_context = ""
        if previous_chapters:
            prev_summaries = []
            for ch in previous_chapters:
                ch_summary = f"Chapter {ch.get('number', '?')}: {ch.get('title', 'Untitled')}\n"
                ch_summary += f"  Synopsis: {ch.get('synopsis', 'N/A')}\n"
                # Include scene summaries if available
                if 'scenes' in ch:
                    for scene in ch['scenes']:
                        ch_summary += f"  - Scene: {scene.get('title', 'Untitled')}: {scene.get('summary', 'N/A')}\n"
                prev_summaries.append(ch_summary)
            prev_context = "\n\nPREVIOUS CHAPTERS (continue the story from here):\n" + "\n".join(prev_summaries)

        # Build global setting context
        setting_context = ""
        if global_setting:
            setting_context = f"\n\nGLOBAL SETTING:\n{global_setting}"

        outline_prompt = f"""Create an outline for Chapter {chapter_number}:

Title: {title}
Premise: {premise}
Genre: {genre}{setting_context}{prev_context}

Provide:
- An engaging chapter title that continues the story
- A 2-3 sentence synopsis that advances from where previous chapters left off
- 3 scene_contexts describing what happens in each scene (1 sentence each)

IMPORTANT RULES:
- Each scene MUST be in a DIFFERENT location or have a distinctly different focus
- Scene 1: Setup/continuation from previous chapter
- Scene 2: Development/complication
- Scene 3: Escalation or cliffhanger
- NO redundant or repetitive scenes - each must advance the story uniquely
- Continue character arcs and plot threads from previous chapters
- Reference events/developments from earlier chapters when relevant"""

        self._log(f"Generating chapter {chapter_number} outline...")
        outline = await self._generate_structured_output(
            system_prompt="You are an expert webtoon story planner who creates compelling serialized narratives.",
            user_prompt=outline_prompt,
            response_schema=ChapterOutline
        )
        self._log(f"Chapter title: {outline.title}")

        scenes = []
        for i, context in enumerate(outline.scene_contexts, 1):
            self._log(f"Generating scene {i}...")
            scene = await self.generate_scene(
                title, premise, genre, characters, locations,
                chapter_number, i, context,
                previous_chapters=previous_chapters,
                global_setting=global_setting
            )
            scenes.append(scene)
            self._log(f"Created {len(scene.segments)} segments")

        return GenChapter(
            id=f"ch{chapter_number}",
            number=chapter_number,
            title=outline.title,
            synopsis=outline.synopsis,
            scenes=scenes,
            status="draft"
        )

    async def generate_webtoon(
        self,
        title: str,
        premise: str,
        genre: str = "fantasy romance",
        style: Optional[GenStyle] = None,
        num_chapters: int = 1,
        provided_characters: Optional[List[GenCharacter]] = None
    ) -> GenWebtoon:
        """Generate a complete webtoon with all details.

        Args:
            title: Webtoon title
            premise: Story premise
            genre: Genre
            style: Art style configuration
            num_chapters: Number of chapters to generate
            provided_characters: Optional list of user-provided characters.
                                These can include reference_image paths for visual consistency.
        """

        characters = await self.generate_characters(title, premise, genre, provided_characters)
        locations = await self.generate_locations(title, premise, genre)

        chapters = []
        for ch_num in range(1, num_chapters + 1):
            chapter = await self.generate_chapter(
                title, premise, genre, characters, locations, ch_num
            )
            chapters.append(chapter)
            total_segs = sum(len(s.segments) for s in chapter.scenes)
            self._log(f"Chapter {ch_num}: {len(chapter.scenes)} scenes, {total_segs} segments")

        return GenWebtoon(
            id=title.lower().replace(" ", "_").replace("-", "_"),
            title=title,
            description=premise,
            premise=premise,
            style=style or GenStyle(),
            characters=characters,
            locations=locations,
            chapters=chapters,
            genre=genre,
            tags=[genre.split()[0], "webtoon", "vertical scroll"]
        )


# =============================================================================
# Convenience function
# =============================================================================

async def generate_webtoon(
    title: str,
    premise: str,
    genre: str = "fantasy romance",
    num_chapters: int = 1,
    output_path: Optional[str] = None,
    api_key: Optional[str] = None,
    model: str = "gemini-3-pro-preview",
    on_progress: Optional[Callable[[str], None]] = None,
    provided_characters: Optional[List[GenCharacter]] = None
) -> StoryGenerationResult:
    """
    Generate a complete webtoon story.

    Args:
        title: Webtoon title
        premise: Story premise/logline
        genre: Genre (default: fantasy romance)
        num_chapters: Number of chapters to generate
        output_path: Path to save webtoon.json (optional)
        api_key: Gemini API key (defaults to env var)
        model: Gemini model to use
        on_progress: Callback for progress updates
        provided_characters: Optional list of user-provided characters.
            Each character can include:
            - name: Character's name
            - description: Personality/background
            - visual_traits: Visual description for image generation
            - reference_image: Path to reference image for visual consistency
            - main: Whether this is a main character (protagonist/love interest)

    Returns:
        StoryGenerationResult with success status and data
    """
    api_key = api_key or os.getenv("GEMINI_API_KEY")

    if not api_key:
        return StoryGenerationResult(
            success=False,
            error="API key required. Set GEMINI_API_KEY environment variable."
        )

    try:
        generator = StoryGenerator(
            api_key=api_key,
            model=model,
            on_progress=on_progress
        )

        webtoon = await generator.generate_webtoon(
            title=title,
            premise=premise,
            genre=genre,
            num_chapters=num_chapters,
            provided_characters=provided_characters
        )

        webtoon_dict = webtoon.model_dump()

        # Save to file if path provided
        if output_path:
            output_path = Path(output_path)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(json.dumps(webtoon_dict, indent=2, default=str))

        # Count totals
        total_scenes = sum(len(ch.scenes) for ch in webtoon.chapters)
        total_segments = sum(
            len(scene.segments)
            for ch in webtoon.chapters
            for scene in ch.scenes
        )

        return StoryGenerationResult(
            success=True,
            webtoon_id=webtoon.id,
            title=webtoon.title,
            output_path=str(output_path) if output_path else "",
            num_characters=len(webtoon.characters),
            num_locations=len(webtoon.locations),
            num_chapters=len(webtoon.chapters),
            num_scenes=total_scenes,
            num_segments=total_segments,
            webtoon_data=webtoon_dict
        )

    except Exception as e:
        return StoryGenerationResult(
            success=False,
            error=str(e)
        )
