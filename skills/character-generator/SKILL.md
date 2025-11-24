# Character Generator

Generate consistent character reference images for webtoon production using Nano Banana API.

## Single Character Generation

```bash
python skills/character-generator/generate_character.py \
  --name "Elara Vance" \
  --visual-traits "Female, early 20s, messy auburn hair, hazel eyes with golden rings" \
  --character-id elara_vance \
  --art-style manhwa \
  --pose reference_sheet \
  --expression neutral \
  --background "pure white" \
  --model hard \
  --output-dir webtoons/the_last_constellation_v2/assets/characters
```

## Batch Character Generation

```bash
python skills/character-generator/generate_characters.py \
  webtoons/the_last_constellation_v2/webtoon.json hard

# Arguments:
#   <webtoon_path>   - Path to webtoon.json
#   [model]          - Model: "easy" or "hard" (default: hard)
```

## Parameters

| Parameter | Required | Default | Description |
|-----------|----------|---------|-------------|
| `--name` | Yes | - | Character name |
| `--visual-traits` | Yes | - | Detailed visual description |
| `--character-id` | No | from name | ID for output filename |
| `--art-style` | No | manhwa | Art style |
| `--color-palette` | No | vibrant | Color palette |
| `--pose` | No | reference_sheet | Pose type |
| `--expression` | No | neutral | Facial expression |
| `--background` | No | pure white | Background description |
| `--model` | No | hard | Model: easy or hard |
| `--output-dir` | No | assets/characters | Output directory |

## Pose Types

| Pose | Description |
|------|-------------|
| `reference_sheet` | Front + three-quarter view, full body (recommended) |
| `portrait` | Head and shoulders, front facing |
| `full_body` | Full standing pose, T-pose or relaxed |
| `bust` | Chest up |
| `profile` | Side view |
| `three_quarter` | Three-quarter view |

## Models

| Model | API Name | Use Case |
|-------|----------|----------|
| `easy` | gemini-2.5-flash-image | Fast, cheaper, good for drafts |
| `hard` | gemini-3-pro-image-preview | Higher quality, final renders |

## Output Structure

```
webtoons/{webtoon_id}/assets/characters/
├── elara_vance.png           # Character image
├── altair_blackwood.png
├── metadata/                 # Job metadata
│   ├── elara_vance.json
│   ├── altair_blackwood.json
│   └── characters_batch_metadata.json
└── raw/                      # Original API output (if applicable)
```

## Metadata Output

Each character generation saves comprehensive metadata:

```json
{
  "success": true,
  "character_id": "elara_vance",
  "character_name": "Elara Vance",
  "timestamp": "2025-01-22T10:30:00",
  "input": {
    "name": "Elara Vance",
    "visual_traits": "Female, early 20s, messy auburn hair...",
    "art_style": "manhwa",
    "color_palette": "vibrant",
    "pose": "reference_sheet",
    "expression": "neutral",
    "background": "pure white",
    "model": "hard"
  },
  "prompt": "Full prompt sent to API...",
  "output": {
    "output_path": "assets/characters/elara_vance.png"
  },
  "api_response": {
    "model_used": "gemini-3-pro-image-preview",
    "usage": {}
  }
}
```

## Best Practices

1. **Use white background** - Clean isolation for consistency in scene generation
2. **Reference sheet pose** - Shows multiple angles for better consistency
3. **Include distinguishing features** - Emphasize unique visual traits
4. **Hard model for main characters** - Better quality for protagonists
5. **Generate before segments** - Characters should be ready before chapter generation

## Environment Variables

```
NANO_BANANA_API_KEY=your_api_key
NANO_BANANA_API_BASE=https://ai.t8star.cn
```

## Dependencies

```bash
pip install requests python-dotenv pillow
```
