#!/usr/bin/env python3
"""
Example usage of Pydantic models for webtoon production.

Demonstrates:
1. Loading/saving webtoon.json
2. Creating content programmatically
3. Getting JSON schema for LLM structured output
4. Building image generation prompts
"""

from pathlib import Path
import json

# Add project root to path for imports
import sys
sys.path.insert(0, str(Path(__file__).parent))

from models import (
    Webtoon,
    Character,
    Chapter,
    Scene,
    Segment,
    Location,
    Style,
    Dialogue,
    SegmentType,
    ScrollPacing,
    Mood,
    ShotType,
)
from models.webtoon import ArtStyle, ColorPalette, ChapterOutline, SceneBreakdown, SegmentGeneration


def example_load_webtoon():
    """Load and validate existing webtoon.json."""
    print("=" * 60)
    print("1. Loading webtoon.json")
    print("=" * 60)

    webtoon_path = Path(__file__).parent / "webtoon.json"
    webtoon = Webtoon.model_validate_json(webtoon_path.read_text())

    print(f"Title: {webtoon.title}")
    print(f"Characters: {[c.name for c in webtoon.characters]}")
    print(f"Chapters: {len(webtoon.chapters)}")

    if webtoon.chapters:
        ch = webtoon.chapters[0]
        print(f"\nFirst chapter: {ch.title}")
        print(f"  Scenes: {len(ch.scenes)}")
        if ch.scenes:
            print(f"  Segments in first scene: {len(ch.scenes[0].segments)}")

    return webtoon


def example_create_webtoon():
    """Create a new webtoon programmatically."""
    print("\n" + "=" * 60)
    print("2. Creating webtoon programmatically")
    print("=" * 60)

    # Create style
    style = Style(
        art_style=ArtStyle.MANHWA,
        color_palette=ColorPalette.VIBRANT,
        line_weight="medium",
        shading_style="cel",
        canvas_width=800,
    )

    # Create character
    hero = Character(
        id="jin",
        name="Jin",
        description="A talented but unmotivated high school student who discovers hidden powers.",
        visual_traits="Messy black hair, sharp brown eyes, school uniform with untucked shirt, always wears red sneakers",
        age="17",
        main=True,
    )

    # Create location
    classroom = Location(
        id="classroom",
        name="Classroom 2-B",
        description="Standard high school classroom with large windows on the left, desks in rows, chalkboard at front. Afternoon sunlight streams in.",
        time_variants=["morning", "afternoon", "sunset"],
    )

    # Create segments
    seg1 = Segment(
        id="ch1_s1_seg01",
        sequence=1,
        segment_type=SegmentType.ESTABLISHING,
        description="Wide shot of high school building exterior. Cherry blossoms falling in spring breeze. Modern architecture, students walking through front gates.",
        characters=[],
        dialogues=[],
        narration="Spring. A season of new beginnings.",
        shot_type=ShotType.EXTREME_WIDE,
        mood=Mood.NEUTRAL,
        scroll_pacing=ScrollPacing.SLOW,
        height_hint="tall",
    )

    seg2 = Segment(
        id="ch1_s1_seg02",
        sequence=2,
        segment_type=SegmentType.DIALOGUE,
        description="Medium shot of Jin slumped at his desk by the window. Chin resting on hand, looking bored. Afternoon light catches dust motes in the air.",
        characters=["jin"],
        dialogues=[
            Dialogue(character_id="jin", text="Same boring day...", style="thought")
        ],
        shot_type=ShotType.MEDIUM,
        mood=Mood.NEUTRAL,
        scroll_pacing=ScrollPacing.NORMAL,
        height_hint="standard",
        location_id="classroom",
    )

    seg3 = Segment(
        id="ch1_s1_seg03",
        sequence=3,
        segment_type=SegmentType.REACTION,
        description="Close-up of Jin's eyes suddenly widening. Pupils dilating, reflection of something bright visible. Expression shifts from bored to alert.",
        characters=["jin"],
        dialogues=[],
        sfx="!",
        shot_type=ShotType.EXTREME_CLOSE_UP,
        mood=Mood.TENSE,
        scroll_pacing=ScrollPacing.DRAMATIC,
        height_hint="short",
    )

    # Create scene
    scene1 = Scene(
        id="ch1_s1",
        sequence=1,
        title="Ordinary Day",
        location_id="classroom",
        time_of_day="afternoon",
        summary="Jin sits bored in class until something catches his attention.",
        mood=Mood.NEUTRAL,
        segments=[seg1, seg2, seg3],
    )

    # Create chapter
    chapter1 = Chapter(
        id="ch1",
        number=1,
        title="Awakening",
        synopsis="Jin's ordinary life is interrupted when he discovers he can see things others cannot.",
        scenes=[scene1],
        status="draft",
    )

    # Create webtoon
    webtoon = Webtoon(
        id="awakening_v1",
        title="Awakening",
        description="A high school student discovers supernatural powers and must navigate a hidden world.",
        premise="Ordinary student gains extraordinary sight",
        style=style,
        characters=[hero],
        locations=[classroom],
        chapters=[chapter1],
        genre="fantasy",
        tags=["supernatural", "school", "action"],
        target_audience="young_adult",
        estimated_chapters=20,
    )

    print(f"Created: {webtoon.title}")
    print(f"Premise: {webtoon.premise}")
    print(f"Style: {webtoon.style.art_style}")

    return webtoon


def example_json_schema():
    """Get JSON schemas for LLM structured output."""
    print("\n" + "=" * 60)
    print("3. JSON Schemas for LLM")
    print("=" * 60)

    # Full webtoon schema (large)
    full_schema = Webtoon.model_json_schema()
    print(f"Full Webtoon schema keys: {list(full_schema.keys())}")

    # Partial schemas for step-by-step generation
    print("\nPartial schemas for LLM generation:")

    outline_schema = ChapterOutline.model_json_schema()
    print(f"\nChapterOutline schema:")
    print(json.dumps(outline_schema, indent=2)[:500] + "...")

    segment_schema = SegmentGeneration.model_json_schema()
    print(f"\nSegmentGeneration schema:")
    print(json.dumps(segment_schema, indent=2)[:500] + "...")


def example_prompt_generation(webtoon: Webtoon):
    """Generate image prompts from segments."""
    print("\n" + "=" * 60)
    print("4. Image Prompt Generation")
    print("=" * 60)

    if not webtoon.chapters or not webtoon.chapters[0].scenes:
        print("No scenes to generate prompts for")
        return

    characters_dict = webtoon.get_characters_dict()

    for segment in webtoon.chapters[0].scenes[0].segments[:2]:
        location = webtoon.get_location(segment.location_id) if segment.location_id else None

        prompt = segment.to_generation_prompt(
            style=webtoon.style,
            characters=characters_dict,
            location=location,
        )

        print(f"\n{segment.id} ({segment.segment_type}):")
        print("-" * 40)
        print(prompt)


def example_save_webtoon(webtoon: Webtoon):
    """Save webtoon to JSON file."""
    print("\n" + "=" * 60)
    print("5. Saving webtoon")
    print("=" * 60)

    output_path = Path(__file__).parent / "example_webtoon.json"
    output_path.write_text(webtoon.model_dump_json(indent=2))
    print(f"Saved to: {output_path}")


if __name__ == "__main__":
    # Run examples
    existing_webtoon = example_load_webtoon()
    new_webtoon = example_create_webtoon()
    example_json_schema()
    example_prompt_generation(new_webtoon)
    example_save_webtoon(new_webtoon)

    print("\n" + "=" * 60)
    print("Done! Check example_webtoon.json for the generated file.")
    print("=" * 60)
