# Story Generator Skill

Generate complete webtoon stories using Gemini structured output API.

## Usage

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

## Parameters

| Parameter | Required | Default | Description |
|-----------|----------|---------|-------------|
| `--title` | Yes | - | Webtoon title |
| `--premise` | Yes | - | Story premise/logline |
| `--genre` | No | "fantasy romance" | Genre |
| `--style` | No | "manhwa style" | Art style reference |
| `--chapters` | No | 1 | Number of chapters to generate |
| `--id` | No | snake_case(title) | Webtoon ID |
| `--output` | No | webtoons/{id}/webtoon.json | Output path |
| `--model` | No | gemini-3-pro-preview | Gemini model |
| `--api-key` | No | GEMINI_API_KEY env | API key |

## Generation Process

The generator creates content in stages for better quality:

1. **Characters** - 3-4 characters with detailed visual descriptions
2. **Locations** - 3-4 key locations with atmosphere details
3. **Chapter Outline** - Title, synopsis, scene contexts
4. **Scenes** - 6-8 segments per scene with full visual descriptions

## Output Structure

```json
{
  "id": "webtoon_id",
  "title": "Title",
  "description": "...",
  "premise": "...",
  "style": { "art_style": "manhwa", ... },
  "characters": [...],
  "locations": [...],
  "chapters": [
    {
      "scenes": [
        {
          "segments": [
            {
              "id": "ch1_s1_seg01",
              "description": "Detailed visual description...",
              "shot_type": "medium",
              "mood": "mysterious",
              "height_hint": "standard",
              "dialogues": [...]
            }
          ]
        }
      ]
    }
  ]
}
```

## Scene Structure Rules

- Each scene MUST be in a DIFFERENT location
- Scene 1: Setup/introduction
- Scene 2: Inciting incident
- Scene 3: Escalation/cliffhanger

## Dialogue Requirements

- 5-8 dialogue lines per scene minimum
- Use dialogue to establish character voice
- Balance visual storytelling with conversation

## Segment Type Rules

| Type | Usage |
|------|-------|
| `establishing` | Wide location shots only |
| `dialogue` | MUST include dialogue lines |
| `action` | Physical movement |
| `reaction` | Emotional close-ups |
| `reveal` | Dramatic visuals (tall/dramatic height) |
| `transition` | Scene/time changes |
| `internal` | Character thoughts (include narration) |

## Environment Variables

Set `GEMINI_API_KEY` in `.env` file:

```
GEMINI_API_KEY=your_api_key_here
```

## Dependencies

```bash
pip install google-genai python-dotenv pydantic
```
