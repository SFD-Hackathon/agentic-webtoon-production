#!/bin/bash
# Upload webtoon assets to R2 (excluding raw folders)

cd /Users/long/Documents/Github/agentic-webtoon-production

find webtoons -type f \( -name "*.jpg" -o -name "*.png" -o -name "*.webp" -o -name "*.json" \) ! -path "*/raw/*" | while read file; do
  # Convert webtoons/the_last_constellation_v2/... to the_last_constellation_v2/...
  r2_path="${file#webtoons/}"
  echo "Uploading: $file -> $r2_path"
  wrangler r2 object put "webtoons/$r2_path" --file="$file" --remote
done

echo "Upload complete!"
