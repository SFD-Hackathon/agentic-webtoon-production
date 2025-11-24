# Location Generator Skill

Generate location/background reference images for webtoon production. These reference images help maintain visual consistency across all segments that take place in the same location.

## Single Location Generation

```bash
python skills/location-generator/generate_location.py \
  --name "Elara's Attic Studio" \
  --description "A cramped but cozy attic apartment with slanted ceiling and skylight" \
  --location-id elaras_attic_studio \
  --art-style manhwa \
  --time-of-day dawn \
  --mood cozy \
  --view-type wide \
  --model hard \
  --output-dir webtoons/the_last_constellation_v2/assets/locations
```

## Batch Location Generation

```bash
python skills/location-generator/generate_locations.py \
  webtoons/the_last_constellation_v2/webtoon.json hard

# Arguments:
#   <webtoon_path>   - Path to webtoon.json
#   [model]          - Model: "easy" or "hard" (default: hard)
```

## Parameters

| Parameter | Required | Default | Description |
|-----------|----------|---------|-------------|
| `--name` | Yes | - | Location name |
| `--description` | Yes | - | Detailed location description |
| `--location-id` | Yes | - | ID for naming output file |
| `--art-style` | No | manhwa | Art style |
| `--color-palette` | No | vibrant | Color palette |
| `--time-of-day` | No | day | Time: dawn, day, afternoon, dusk, night, overcast |
| `--mood` | No | neutral | Mood/atmosphere |
| `--view-type` | No | wide | View: wide, medium, detail, panoramic |
| `--model` | No | hard | Model: easy or hard |
| `--output-dir` | No | assets/locations | Output directory |
| `--reference-images` | No | - | Reference image paths/URLs |

## Models

| Model | API Name | Use Case |
|-------|----------|----------|
| `easy` | gemini-2.5-flash-image | Fast, cheaper, good for drafts |
| `hard` | gemini-3-pro-image-preview | Higher quality, final renders |

## Output Structure

```
webtoons/{webtoon_id}/assets/locations/
├── elaras_attic_studio.jpg      # Processed (800x600)
├── st_judes_sculpture_hall.jpg
├── the_nebula_lounge.jpg
├── metadata/
│   ├── elaras_attic_studio.json
│   └── ...
└── raw/                          # Original API output
    ├── elaras_attic_studio.jpg
    └── ...
```

## Usage in Image Generation

Location references are automatically used by `generate_chapter.py` when generating segment images. The chapter generator:

1. Looks for `assets/locations/{location_id}.jpg`
2. Passes it as the first reference image for each segment in that scene
3. This helps maintain environment consistency across all segments in a scene

## Best Practices

1. **Generate locations BEFORE chapters** - Run location generation before generating segment images
2. **Use consistent time_of_day** - Match the scene's time_of_day setting
3. **Empty scenes** - Location references should NOT include characters
4. **Wide view preferred** - Wide establishing shots work best as references

## Environment Variables

```
NANO_BANANA_API_KEY=your_api_key
NANO_BANANA_API_BASE=https://ai.t8star.cn
```

## Dependencies

```bash
pip install requests python-dotenv pillow
```
