# Image Generator Skill

Generate webtoon segment images - either individually or batch for entire chapters.

## Single Segment Generation

```bash
python skills/image-generator/generate_segment.py \
  --description "Wide establishing shot of Elara's attic studio at dawn" \
  --segment-id ch1_s1_seg01 \
  --art-style manhwa \
  --shot-type wide \
  --mood melancholic \
  --height-hint tall \
  --model hard \
  --output-dir webtoons/the_last_constellation_v2/assets/chapters/ch1
```

### Parameters

| Parameter | Required | Default | Description |
|-----------|----------|---------|-------------|
| `--description` | Yes | - | Visual description for the segment |
| `--segment-id` | No | "segment" | ID for naming output file |
| `--art-style` | No | manhwa | Art style |
| `--shot-type` | No | medium | Shot type |
| `--mood` | No | neutral | Mood/atmosphere |
| `--height-hint` | No | standard | Height: short, standard, tall, dramatic |
| `--model` | No | easy | Model: easy or hard |
| `--output-dir` | No | assets/chapters | Output directory |
| `--reference-images` | No | - | Reference image paths/URLs (max 10 for hard model) |

## Batch Chapter Generation

```bash
python skills/image-generator/generate_chapter.py \
  webtoons/the_last_constellation_v2/webtoon.json 1 hard

# Arguments:
#   <webtoon_path>   - Path to webtoon.json
#   [chapter_number] - Chapter number (default: 1)
#   [model]          - Model: "easy" or "hard" (default: hard)
```

## Intra-Scene Consistency

The chapter generator automatically maintains visual consistency within scenes by:

1. **Location References** - Looks for `assets/locations/{location_id}.jpg` and passes it as reference
2. **Character References** - Looks for `assets/characters/{character_id}.jpg` for characters in each segment
3. **Previous Segment References** - Uses the last 1-2 generated images from the same scene as references

Reference priority (max 10 total for hard model):
1. Location reference (if available)
2. Character references (up to 3 characters in segment)
3. Previous scene images (fills remaining slots, up to ~6)

## Metadata Tracking

Each generation job outputs comprehensive metadata JSON:

### Segment Metadata (`metadata/{segment_id}.json`)
```json
{
  "success": true,
  "segment_id": "ch1_s1_seg01",
  "timestamp": "2025-01-22T10:30:00",
  "input": {
    "description": "...",
    "art_style": "manhwa",
    "shot_type": "wide",
    "mood": "melancholic",
    "height_hint": "tall",
    "characters": null,
    "reference_images": ["assets/locations/..."],
    "model": "hard"
  },
  "prompt": "Full prompt sent to API...",
  "output": {
    "output_path": "assets/chapters/ch1/ch1_s1_seg01.jpg",
    "raw_path": "assets/chapters/ch1/raw/ch1_s1_seg01.jpg",
    "dimensions": {"width": 800, "height": 900}
  },
  "api_response": {
    "model_used": "gemini-3-pro-image-preview",
    "usage": {}
  }
}
```

### Chapter Metadata (`metadata/chapter_1_metadata.json`)
```json
{
  "chapter_id": "ch1",
  "chapter_number": 1,
  "title": "The Golden Gaze",
  "model": "hard",
  "started_at": "2025-01-22T10:00:00",
  "completed_at": "2025-01-22T10:45:00",
  "duration_seconds": 2700,
  "webtoon_id": "the_last_constellation_v2",
  "total_segments": 24,
  "successful_segments": 24,
  "failed_segments": 0,
  "scenes": [...]
}
```

## Models

| Model | API Name | Use Case |
|-------|----------|----------|
| `easy` | gemini-2.5-flash-image | Fast, cheaper, good for drafts |
| `hard` | gemini-3-pro-image-preview | Higher quality, final renders |

## Output Structure

```
webtoons/{webtoon_id}/assets/chapters/ch{N}/
├── ch1_s1_seg01.jpg      # Processed (resized to target)
├── ch1_s1_seg02.jpg
├── ...
├── metadata/             # Job metadata
│   ├── ch1_s1_seg01.json
│   ├── ch1_s1_seg02.json
│   ├── ...
│   └── chapter_1_metadata.json
└── raw/                  # Original API output
    ├── ch1_s1_seg01.jpg
    └── ...
```

## Image Dimensions

Based on `height_hint`:

| Height Hint | Width | Height |
|-------------|-------|--------|
| `short` | 800px | 400px |
| `standard` | 800px | 600px |
| `tall` | 800px | 900px |
| `dramatic` | 800px | 1200px |

## Recommended Workflow

For best results, generate assets in this order:

1. **Characters first** - `skills/character-generator/generate_characters.py`
2. **Locations second** - `skills/location-generator/generate_locations.py`
3. **Segments last** - `skills/image-generator/generate_chapter.py`

This ensures character and location references are available for segment generation.

## Environment Variables

```
NANO_BANANA_API_KEY=your_api_key
NANO_BANANA_API_BASE=https://ai.t8star.cn
```

## Dependencies

```bash
pip install requests python-dotenv pillow
```
