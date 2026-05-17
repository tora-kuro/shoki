#!/usr/bin/env python3
"""Remove green chroma-key background from raster assets exported from Figma.

v0.5.3 F16: Figma の image fill は RGB 単一画像で背景透過が無いケースがある (撮影画像
そのままを Figma にアップロードしている等)。Figma renderer は親 Frame と同色のため
緑背景が同化して見えるが、ブラウザでは色差でハロー (縁) が浮く。Pillow で chroma key
透過化して RGBA に変換する。

Usage:
  python3 scripts/chroma-key-bg-removal.py <image-path> [--green-rgb 71,112,76] [--tolerance 60]
"""
import sys
import argparse
from pathlib import Path
import numpy as np
from PIL import Image


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('path', type=Path)
    ap.add_argument('--green-rgb', default='71,112,76',
                    help='Reference green RGB to remove. Default 71,112,76 (FreshGo banner asset).')
    ap.add_argument('--tolerance', type=int, default=60,
                    help='Euclidean distance threshold around the reference green. Higher removes more.')
    ap.add_argument('--feather', type=int, default=2,
                    help='Feather alpha at edges (px). 0 = hard edge.')
    # v0.8.0 F38: 他 scripts と CLI を揃えるため受理 (本 script は API 不使用なので未使用)
    ap.add_argument('--token', default=None, help='(unused; CLI consistency only)')
    ap.add_argument('--file-key', default=None, help='(unused; CLI consistency only)')
    args = ap.parse_args()

    ref = tuple(int(v) for v in args.green_rgb.split(','))
    img = Image.open(args.path).convert('RGBA')
    arr = np.array(img)

    rgb = arr[:, :, :3].astype(np.int16)
    dist = np.sqrt(((rgb - np.array(ref, dtype=np.int16)) ** 2).sum(axis=2))

    # Hard mask: distance to reference green within tolerance => transparent.
    mask = dist < args.tolerance

    # Optional feathering: distances slightly above tolerance get partial alpha,
    # to avoid hard edge against subject.
    if args.feather > 0:
        feather_band = (dist >= args.tolerance) & (dist < args.tolerance + args.feather * 4)
        partial_alpha = np.clip(
            ((dist - args.tolerance) / (args.feather * 4) * 255).astype(np.uint8),
            0, 255,
        )
        arr[feather_band, 3] = partial_alpha[feather_band]

    arr[mask, 3] = 0
    out = Image.fromarray(arr, mode='RGBA')
    out.save(args.path, optimize=True)

    transparent_px = int(mask.sum())
    print(f'  {args.path}: tolerance={args.tolerance}, transparent={transparent_px}/{mask.size} ({transparent_px/mask.size*100:.1f}%)')


if __name__ == '__main__':
    main()
