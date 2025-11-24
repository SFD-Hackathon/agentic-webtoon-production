# Expression Generator

Generate character expression sheets or individual expression images for webtoon production.

## Features

- **Expression sheets**: Multiple expressions in one grid image
- **Individual mode**: Separate image for each expression
- **Standard set**: 8 common expressions included by default
- **Custom expressions**: Specify your own expression list

## Usage

### Generate Expression Sheet (Default)

```bash
python generate_expressions.py \
  --name "Yuna" \
  --visual-traits "Young woman, long black hair, amber eyes, fair skin"
```

This generates a single image with 8 expressions in a grid.

### Generate Individual Expressions

```bash
python generate_expressions.py \
  --name "Yuna" \
  --visual-traits "Young woman, long black hair, amber eyes, fair skin" \
  --mode individual
```

This generates 8 separate images, one per expression.

### Custom Expressions

```bash
python generate_expressions.py \
  --name "Yuna" \
  --visual-traits "Young woman, long black hair, amber eyes, fair skin" \
  --expressions happy sad angry smirk crying
```

## Options

| Option | Default | Description |
|--------|---------|-------------|
| `--name` | required | Character name |
| `--visual-traits` | required | Visual description |
| `--character-id` | from name | ID for filenames |
| `--expressions` | standard set | List of expressions |
| `--mode` | sheet | `sheet` (one grid) or `individual` (separate files) |
| `--art-style` | manhwa | Art style |
| `--model` | hard | easy or hard |
| `--output-dir` | assets/characters | Output directory |

## Standard Expressions

When `--expressions` is not specified:
- neutral
- happy
- sad
- angry
- surprised
- embarrassed
- worried
- determined

## Output

### Sheet Mode
```json
{
  "success": true,
  "character_id": "yuna",
  "character_name": "Yuna",
  "mode": "sheet",
  "results": [
    {
      "type": "sheet",
      "expressions": ["neutral", "happy", "sad", ...],
      "output_path": "assets/characters/yuna_expressions.png"
    }
  ]
}
```

### Individual Mode
```json
{
  "success": true,
  "character_id": "yuna",
  "character_name": "Yuna",
  "mode": "individual",
  "results": [
    {"expression": "neutral", "output_path": "assets/characters/yuna_neutral.png"},
    {"expression": "happy", "output_path": "assets/characters/yuna_happy.png"},
    ...
  ]
}
```

## File Naming

- Sheet mode: `{character_id}_expressions.png`
- Individual mode: `{character_id}_{expression}.png`

## Tips

- Use `sheet` mode for quick reference overview
- Use `individual` mode if you need high-quality separate images
- Keep visual traits identical to character-generator for consistency
- Use `hard` model for main characters

## Environment Variables

```
NANO_BANANA_API_KEY=your_api_key_here
NANO_BANANA_API_BASE=https://ai.t8star.cn/
```

## Dependencies

```bash
pip install requests python-dotenv
```
