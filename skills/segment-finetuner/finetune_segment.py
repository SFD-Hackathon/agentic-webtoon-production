#!/usr/bin/env python3
"""
Fine-tune existing segment images with targeted edits.

Examples:
    # Fix hair color
    python skills/segment-finetuner/finetune_segment.py \
        webtoons/my_webtoon/assets/chapters/ch5/ch5_s3_seg02.jpg \
        --edit "Change the woman's hair color to auburn/copper-red"

    # Fix with character reference
    python skills/segment-finetuner/finetune_segment.py \
        webtoons/my_webtoon/assets/chapters/ch5/ch5_s3_seg02.jpg \
        --edit "Match the woman's hair color to the reference" \
        --reference webtoons/my_webtoon/assets/characters/elara_vance.png

    # Save to different path (don't overwrite)
    python skills/segment-finetuner/finetune_segment.py \
        input.jpg --edit "Fix eye color to blue" --output output.jpg

    # Batch edit multiple segments
    python skills/segment-finetuner/finetune_segment.py \
        ch5_s3_seg02.jpg ch5_s3_seg03.jpg \
        --edit "Change hair to auburn" \
        --reference elara_vance.png
"""

import argparse
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from capabilities.segment_finetuner import finetune_segment, finetune_batch


def progress_callback(msg: str):
    print(f"  {msg}")


def batch_progress_callback(current: int, total: int, msg: str):
    print(f"[{current}/{total}] {msg}")


def batch_complete_callback(result):
    if result.success:
        print(f"  SUCCESS: {result.output_path}")
        if result.backup_path:
            print(f"  Backup: {result.backup_path}")
    else:
        print(f"  FAILED: {result.error}")


def main():
    parser = argparse.ArgumentParser(
        description="Fine-tune segment images with targeted edits",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Fix hair color
  python finetune_segment.py segment.jpg --edit "Change hair to auburn"

  # Use reference image
  python finetune_segment.py segment.jpg --edit "Match hair color to reference" \\
      --reference character.png

  # Batch edit
  python finetune_segment.py seg1.jpg seg2.jpg --edit "Fix hair color to auburn"
        """
    )

    parser.add_argument("images", nargs="+", help="Image(s) to fine-tune")
    parser.add_argument("--edit", "-e", required=True,
                        help="Edit instruction (what to change)")
    parser.add_argument("--reference", "-r",
                        help="Reference image for matching features")
    parser.add_argument("--output", "-o",
                        help="Output path (only for single image, default: overwrite)")
    parser.add_argument("--no-backup", action="store_true",
                        help="Don't create backup when overwriting")
    parser.add_argument("--model", default="gemini-3-pro-image-preview",
                        help="Model to use")

    args = parser.parse_args()

    if len(args.images) == 1:
        # Single image
        image_path = args.images[0]
        print(f"Fine-tuning: {image_path}")
        print(f"Edit: {args.edit}")
        if args.reference:
            print(f"Reference: {args.reference}")

        result = finetune_segment(
            image_path=image_path,
            edit_instruction=args.edit,
            output_path=args.output,
            reference_image=args.reference,
            create_backup=not args.no_backup,
            model=args.model,
            on_progress=progress_callback
        )

        if result.success:
            print(f"\nSUCCESS: {result.output_path}")
            if result.backup_path:
                print(f"Backup saved: {result.backup_path}")
        else:
            print(f"\nFAILED: {result.error}")
            sys.exit(1)

    else:
        # Batch mode
        if args.output:
            print("Warning: --output ignored in batch mode")

        edits = []
        for img in args.images:
            edits.append({
                'image_path': img,
                'edit_instruction': args.edit,
                'reference_image': args.reference
            })

        print(f"Batch fine-tuning {len(edits)} images...")
        print(f"Edit: {args.edit}")
        if args.reference:
            print(f"Reference: {args.reference}")
        print()

        results = finetune_batch(
            edits=edits,
            create_backup=not args.no_backup,
            model=args.model,
            on_progress=batch_progress_callback,
            on_complete=batch_complete_callback
        )

        # Summary
        successful = sum(1 for r in results if r.success)
        failed = len(results) - successful

        print()
        print(f"Complete: {successful} succeeded, {failed} failed")

        if failed > 0:
            sys.exit(1)


if __name__ == "__main__":
    main()
