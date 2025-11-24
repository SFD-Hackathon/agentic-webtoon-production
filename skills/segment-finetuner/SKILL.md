# Segment Finetuner Skill

Fine-tune existing segment images with targeted edits while preserving composition. Useful for fixing character consistency issues (hair color, eye color, clothing) after initial generation.

## Single Image Fine-tuning

```bash
python skills/segment-finetuner/finetune_segment.py \
  webtoons/my_webtoon/assets/chapters/ch5/ch5_s3_seg02.jpg \
  --edit "Change the woman's hair color to auburn/copper-red"
```

### With Reference Image

```bash
python skills/segment-finetuner/finetune_segment.py \
  webtoons/my_webtoon/assets/chapters/ch5/ch5_s3_seg02.jpg \
  --edit "Match the woman's hair color to the reference" \
  --reference webtoons/my_webtoon/assets/characters/elara_vance.png
```

### Save to Different Path

```bash
python skills/segment-finetuner/finetune_segment.py \
  input.jpg \
  --edit "Fix eye color to blue" \
  --output output.jpg
```

## Batch Fine-tuning

Apply the same edit to multiple segments:

```bash
python skills/segment-finetuner/finetune_segment.py \
  ch5_s3_seg02.jpg ch5_s3_seg03.jpg ch5_s3_seg04.jpg \
  --edit "Change hair to auburn" \
  --reference elara_vance.png
```

## Parameters

| Parameter | Required | Default | Description |
|-----------|----------|---------|-------------|
| `images` | Yes | - | One or more image paths to fine-tune |
| `--edit`, `-e` | Yes | - | Edit instruction (what to change) |
| `--reference`, `-r` | No | - | Reference image for matching features |
| `--output`, `-o` | No | overwrite | Output path (single image only) |
| `--no-backup` | No | false | Don't create backup when overwriting |
| `--model` | No | gemini-3-pro-image-preview | Model to use |

## Python API

```python
from capabilities.segment_finetuner import finetune_segment, finetune_batch, FinetuneResult

# Single image
result = finetune_segment(
    image_path="assets/chapters/ch5/ch5_s3_seg02.jpg",
    edit_instruction="Change the woman's hair color to auburn",
    reference_image="assets/characters/elara_vance.png",  # optional
    output_path="assets/chapters/ch5/ch5_s3_seg02.jpg",   # optional, defaults to overwrite
    preserve_composition=True,
    create_backup=True,
    on_progress=lambda msg: print(msg)
)

if result.success:
    print(f"Saved to: {result.output_path}")
    print(f"Backup at: {result.backup_path}")
else:
    print(f"Error: {result.error}")

# Batch processing
edits = [
    {"image_path": "seg01.jpg", "edit_instruction": "Fix hair color to auburn"},
    {"image_path": "seg02.jpg", "edit_instruction": "Fix hair color to auburn"},
]

results = finetune_batch(
    edits=edits,
    reference_image="character.png",
    on_progress=lambda cur, total, msg: print(f"[{cur}/{total}] {msg}"),
    on_complete=lambda r: print(f"Done: {r.output_path}")
)
```

## Result Object

```python
@dataclass
class FinetuneResult:
    success: bool          # Whether edit succeeded
    input_path: str        # Original image path
    output_path: str       # Where result was saved
    edit_instruction: str  # The edit that was applied
    timestamp: str         # ISO timestamp
    model_used: str        # Model used for generation
    backup_path: str       # Path to backup (if created)
    error: str             # Error message (if failed)
```

## Backup Behavior

When overwriting the original image (default behavior):
- Backups are created in a `backups/` subdirectory
- Named with timestamp: `{original_name}_{YYYYMMDD_HHMMSS}.jpg`
- Use `--no-backup` to disable

```
assets/chapters/ch5/
├── ch5_s3_seg02.jpg          # Edited image
└── backups/
    └── ch5_s3_seg02_20250122_103045.jpg  # Original backup
```

## Common Use Cases

### Fix Hair Color Across Multiple Segments

```bash
# Find all segments with wrong hair color, then batch fix
python skills/segment-finetuner/finetune_segment.py \
  webtoons/my_webtoon/assets/chapters/ch5/*.jpg \
  --edit "Change the woman's hair from light brown to auburn/copper-red" \
  --reference webtoons/my_webtoon/assets/characters/elara_vance.png
```

### Fix Eye Color

```bash
python skills/segment-finetuner/finetune_segment.py \
  segment.jpg \
  --edit "Change the character's eye color from brown to bright blue"
```

### Fix Clothing

```bash
python skills/segment-finetuner/finetune_segment.py \
  segment.jpg \
  --edit "Change the character's shirt from white to navy blue hoodie"
```

### Match Character to Reference Sheet

```bash
python skills/segment-finetuner/finetune_segment.py \
  segment.jpg \
  --edit "Match the character's appearance (hair, eyes, clothing) to the reference image" \
  --reference character_reference.png
```

## Best Practices

1. **Be specific** - "Change hair to auburn" is better than "fix the hair"
2. **Use reference images** - Helps maintain consistency across edits
3. **Keep backups** - Don't use `--no-backup` until you've verified results
4. **One change at a time** - Multiple changes may conflict; do them sequentially
5. **Check lighting** - Some edits may affect lighting; review results carefully

## Edit Instruction Guidelines

### Good Instructions
- "Change the woman's hair color from light brown to auburn/copper-red"
- "Make the character's eyes bright blue instead of brown"
- "Change the hoodie color from white to navy blue"
- "Match the character's hair color to the reference image"

### Avoid
- Vague instructions ("fix the colors")
- Multiple unrelated changes in one edit
- Instructions that would change composition ("move the character left")
- Adding new elements ("add a hat to the character")

## Environment Variables

```bash
NANO_BANANA_API_KEY=your_api_key
NANO_BANANA_API_BASE=https://ai.t8star.cn  # Optional, has default
```

## Dependencies

```bash
pip install requests python-dotenv
```
