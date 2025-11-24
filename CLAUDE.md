# Agentic Webtoon Production

AI-powered vertical scroll webtoon creation with Pydantic models for LLM integration.

## Project Structure

```
agentic-webtoon-production/
├── webtoons/                     # Each webtoon in its own folder
│   └── {webtoon_id}/
│       ├── webtoon.json          # Story data (validates against Pydantic models)
│       └── assets/
│           ├── characters/       # Character portraits, expressions
│           ├── covers/           # Series and chapter covers
│           └── chapters/ch{N}/   # Generated segment images
├── models/                       # Pydantic schema definitions
│   ├── __init__.py
│   └── webtoon.py                # Core models: Webtoon, Chapter, Scene, Segment
├── skills/                       # AI generation tools
│   ├── story-generator/          # Generate complete webtoon.json via Gemini
│   ├── image-generator/          # Generate segment images (single or batch)
│   ├── character-generator/      # Generate character reference sheets
│   └── expression-generator/     # Generate expression sheets
├── server.py                     # Local viewer web server
├── CLAUDE.md
├── requirements.txt
└── .env
```

## Vertical Scroll Format

This project uses the **vertical scroll webtoon format** (LINE Webtoon, Tapas style):

- **Single column** - Full-width images flow vertically
- **No panel borders** - Seamless scroll experience
- **Variable height** - Each segment has appropriate height for content
- **Scroll pacing** - Dramatic reveals, pauses, quick beats

### Content Hierarchy

```
Webtoon
└── Chapter
    └── Scene (location/time unit)
        └── Segment (single generated image)
```

## Pydantic Models

### Quick Start

```python
from pathlib import Path
from models import Webtoon, Chapter, Scene, Segment

# Load existing webtoon
webtoon_path = Path("webtoons/the_last_constellation/webtoon.json")
webtoon = Webtoon.model_validate_json(webtoon_path.read_text())

# Access data
for chapter in webtoon.chapters:
    for scene in chapter.scenes:
        for segment in scene.segments:
            print(f"{segment.id}: {segment.segment_type}")

# Save changes
webtoon_path.write_text(webtoon.model_dump_json(indent=2))

# Get JSON schema for LLM
schema = Webtoon.model_json_schema()
```

### LLM Structured Output

```python
from models import Webtoon, SegmentGeneration, SceneBreakdown

# Get schema for LLM to generate segments
segment_schema = SegmentGeneration.model_json_schema()

# Use with OpenAI/Anthropic structured output
response = client.chat.completions.create(
    model="gpt-4o",
    messages=[...],
    response_format={"type": "json_schema", "json_schema": segment_schema}
)
```

## Core Models

### Webtoon (Root)

```python
class Webtoon(BaseModel):
    id: str                    # Unique ID (snake_case)
    title: str
    description: str
    premise: str               # One-line logline
    style: Style               # Global art configuration
    characters: list[Character]
    locations: list[Location]
    chapters: list[Chapter]
    genre: str | None
    tags: list[str]
```

### Style

```python
class Style(BaseModel):
    art_style: ArtStyle        # manhwa, manga, anime, western, realistic
    color_palette: ColorPalette # vibrant, muted, pastel, monochrome
    line_weight: str           # thin, medium, thick
    shading_style: str         # cel, soft, dramatic, flat
    canvas_width: int          # Default: 800px
    background_style: str      # detailed, simple, minimal
```

### Character

```python
class Character(BaseModel):
    id: str
    name: str
    description: str           # Personality, background
    visual_traits: str         # Hair, eyes, clothing - for image gen
    age: str | None
    main: bool
    expressions: list[CharacterExpression]
    url: HttpUrl | None        # Main portrait
```

### Scene

```python
class Scene(BaseModel):
    id: str                    # e.g., "ch1_s1"
    sequence: int
    title: str | None
    location_id: str | None
    time_of_day: str | None
    weather: str | None
    summary: str
    mood: Mood
    segments: list[Segment]
```

### Segment (Core Visual Unit)

```python
class Segment(BaseModel):
    id: str                    # e.g., "ch1_s1_seg01"
    sequence: int
    segment_type: SegmentType  # establishing, dialogue, action, reveal...
    description: str           # Visual description for image gen
    characters: list[str]      # Character IDs
    dialogues: list[Dialogue]  # Speech bubbles
    narration: str | None      # Narrator box
    sfx: str | None            # Sound effects
    shot_type: ShotType        # close_up, medium, wide...
    mood: Mood
    scroll_pacing: ScrollPacing # quick, normal, slow, dramatic
    height_hint: str           # short, standard, tall, dramatic
    url: HttpUrl | None        # Generated image URL
```

## Enums Reference

### SegmentType

| Type | Use Case |
|------|----------|
| `establishing` | Wide shots, location intro |
| `dialogue` | Character conversation |
| `action` | Movement, fighting |
| `reaction` | Emotional response (great for reveals) |
| `reveal` | Dramatic reveal (use tall height) |
| `transition` | Scene change, time skip |
| `narration` | Text-heavy narrator box |
| `flashback` | Memory sequence |
| `internal` | Character thoughts |
| `sfx` | Sound effect focused |

### ScrollPacing

| Pacing | Height | Effect |
|--------|--------|--------|
| `quick` | short | Fast reading, rapid beats |
| `normal` | standard | Regular pacing |
| `slow` | tall | Give reader time to absorb |
| `dramatic` | dramatic | Tension building, whitespace |
| `pause` | variable | Full stop moment |

### ShotType

| Shot | Use |
|------|-----|
| `extreme_close_up` | Eyes, hands, details |
| `close_up` | Face, emotions |
| `medium` | Waist up, dialogue |
| `medium_wide` | Full body + environment |
| `wide` | Multiple characters, action |
| `extreme_wide` | Landscapes, establishing |
| `over_shoulder` | POV conversation |
| `birds_eye` | Top-down |
| `worms_eye` | Looking up, dramatic |

### Height Hints

| Hint | Pixels | Use |
|------|--------|-----|
| `short` | ~400px | Quick reactions, SFX |
| `standard` | ~600px | Normal dialogue/action |
| `tall` | ~900px | Important moments |
| `dramatic` | ~1200px | Major reveals, splash |

## Initial Setup

```bash
cd agentic-webtoon-production

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env with your API keys
```

## Skills

| Skill | Purpose |
|-------|---------|
| `story-generator` | Generate complete webtoon.json with characters, locations, chapters via Gemini |
| `image-generator` | Generate segment images (single or batch for chapters) |
| `character-generator` | Generate character reference sheets (white background) |
| `expression-generator` | Generate expression sheets |
| `segment-finetuner` | Fine-tune existing segment images with targeted edits (fix hair, eyes, clothing) |

### Story Generator

```bash
# Generate a complete webtoon with characters, locations, and chapters
python skills/story-generator/generate_story.py \
  --title "The Last Constellation" \
  --premise "A struggling art student discovers she can see the true forms of ancient gods" \
  --genre "fantasy romance" \
  --style "manhwa style similar to Lore Olympus" \
  --chapters 1 \
  --id "the_last_constellation_v2" \
  --output "webtoons/the_last_constellation_v2/webtoon.json" \
  --model "gemini-3-pro-preview"
```

### Image Generator

```bash
# Single segment
python skills/image-generator/generate_segment.py \
  --description "Wide establishing shot of Elara's attic studio at dawn" \
  --segment-id ch1_s1_seg01 \
  --art-style manhwa \
  --shot-type wide \
  --mood melancholic \
  --height-hint tall \
  --model hard \
  --output-dir webtoons/the_last_constellation_v2/assets/chapters/ch1

# Batch generate entire chapter
python skills/image-generator/generate_chapter.py \
  webtoons/the_last_constellation_v2/webtoon.json 1 hard
```

### Character Generator

Generates character reference sheets optimized for visual consistency across segments.

**Best Practices for Reference Sheets:**
- **White background** - Clean isolation for reuse as reference
- **Multiple angles or clear front view** - Helps maintain consistency
- **Neutral pose** - Standing straight, no props or action
- **Emphasis on distinguishing features** - Hair, eyes, clothing details
- **No environment** - Character only, not in a scene

```bash
python skills/character-generator/generate_character.py \
  --name "Elara Vance" \
  --visual-traits "Female, auburn hair in messy bun, hazel eyes with golden rings, pale skin with paint smudges, beige cardigan" \
  --character-id elara_vance \
  --art-style manhwa \
  --pose reference_sheet \
  --expression neutral \
  --background "pure white" \
  --model hard \
  --output-dir webtoons/the_last_constellation_v2/assets/characters
```

**Pose Options:**
| Pose | Description |
|------|-------------|
| `reference_sheet` | Front + three-quarter view, full body (default) |
| `portrait` | Head and shoulders, front facing |
| `full_body` | Full body, T-pose or relaxed |
| `bust` | Chest up, front facing |
| `profile` | Side view silhouette |

### Expression Generator

```bash
python skills/expression-generator/generate_expressions.py \
  --name "Elara Vance" \
  --visual-traits "Auburn hair, hazel eyes with golden rings" \
  --character-id elara_vance \
  --mode sheet \
  --output-dir webtoons/the_last_constellation_v2/assets/characters
```

### Segment Finetuner

Fine-tune existing segment images with targeted edits while preserving composition. Useful for fixing character consistency issues after initial generation.

```bash
# Fix hair color
python skills/segment-finetuner/finetune_segment.py \
  webtoons/my_webtoon/assets/chapters/ch5/ch5_s3_seg02.jpg \
  --edit "Change the woman's hair color to auburn/copper-red"

# With character reference image
python skills/segment-finetuner/finetune_segment.py \
  webtoons/my_webtoon/assets/chapters/ch5/ch5_s3_seg02.jpg \
  --edit "Match the woman's hair color to the reference" \
  --reference webtoons/my_webtoon/assets/characters/elara_vance.png

# Batch edit multiple segments
python skills/segment-finetuner/finetune_segment.py \
  ch5_s3_seg02.jpg ch5_s3_seg03.jpg ch5_s3_seg04.jpg \
  --edit "Change hair to auburn" \
  --reference elara_vance.png
```

**Parameters:**
| Parameter | Required | Description |
|-----------|----------|-------------|
| `images` | Yes | One or more image paths to fine-tune |
| `--edit`, `-e` | Yes | Edit instruction (what to change) |
| `--reference`, `-r` | No | Reference image for matching features |
| `--output`, `-o` | No | Output path (single image only, default: overwrite) |
| `--no-backup` | No | Don't create backup when overwriting |
| `--model` | No | Model to use (default: gemini-3-pro-image-preview) |

**Common Use Cases:**
- Fix hair/eye color inconsistencies across segments
- Match character appearance to reference sheet
- Correct clothing colors or details

## Workflow

### 1. Create New Webtoon

```bash
mkdir -p webtoons/my_webtoon/assets/{characters,chapters,covers}
```

### 2. Define Story

Create `webtoons/my_webtoon/webtoon.json` or use Python:

```python
from models import Webtoon, Character, Style, ArtStyle

webtoon = Webtoon(
    id="my_story_v1",
    title="My Story",
    description="An epic tale...",
    premise="A hero's journey",
    style=Style(art_style=ArtStyle.MANHWA),
    characters=[
        Character(
            id="hero",
            name="Hero",
            description="Brave protagonist",
            visual_traits="Black spiky hair, blue eyes, white hoodie"
        )
    ],
    chapters=[]
)
```

### 3. Generate Content with LLM

Use partial models for step-by-step generation:

```python
from models import ChapterOutline, SceneBreakdown, SegmentGeneration

# Step 1: Generate chapter outlines
outline_schema = ChapterOutline.model_json_schema()

# Step 2: Break chapters into scenes
scene_schema = SceneBreakdown.model_json_schema()

# Step 3: Generate segment details
segment_schema = SegmentGeneration.model_json_schema()
```

### 4. Generate Images

```python
segment = webtoon.chapters[0].scenes[0].segments[0]

# Build prompt from segment
prompt = segment.to_generation_prompt(
    style=webtoon.style,
    characters=webtoon.get_characters_dict(),
    location=webtoon.get_location(segment.location_id)
)

# Send to image generation API
# ...
```

## Segment Description Guidelines

### Good Descriptions

```
"Medium shot of Yuna at cafe window, both hands wrapped around
steaming coffee cup. Side-lit by morning sun, soft shadows on
face. Expression contemplative, slight furrow in brow. Steam
rises in wisps. Warm color temperature, manhwa style clean lines."
```

### Include

- **Shot type** - Match the `shot_type` field
- **Character pose** - Specific body position
- **Expression** - Emotional state visible
- **Lighting** - Direction, quality, color temp
- **Composition** - Where in frame, what's visible
- **Style cues** - Reinforce art_style

### Avoid

- Vague descriptions ("character looks sad")
- Multiple actions ("walks in and sits down")
- Text in image (dialogue handled separately)
- Camera movement (static images)

## File Naming Convention

```
webtoons/{webtoon_id}/
├── webtoon.json
└── assets/
    ├── characters/
    │   ├── {character_id}.png
    │   └── {character_id}_expressions.png
    ├── covers/
    │   ├── series_cover.png
    │   └── ch{N}_cover.png
    └── chapters/
        └── ch{N}/
            └── {segment_id}.png
```

## Local Viewer

A simple web server for viewing chapters locally with smooth mobile scrolling.

```bash
python server.py
# Opens at http://localhost:8000
```

**Features:**
- Serves webtoons directory
- Chapter viewer with lazy-loaded segment images
- Index page listing available webtoons and chapters
- Works on mobile browsers
- Live view as new segments are generated

## Environment Variables

```bash
# .env file
GEMINI_API_KEY=your_gemini_key        # For story-generator
NANO_BANANA_API_KEY=your_api_key      # For image generation
NANO_BANANA_API_BASE=https://api.url  # Image API base URL
```
