#!/usr/bin/env python3
"""
SynthID Remover v1 (experimental, local-only)

What v1 does deterministically:
  - Rebuilds the image container from raw pixels, which drops
    EXIF / XMP / IPTC / ICC and C2PA manifest chunks (JUMBF/caBX/APP11).
    This part is verifiable locally with the `identify` command.

What v1 does experimentally (NO guarantee):
  - `light` / `deep` modes apply signal-domain disruption
    (resampling, recompression, bounded Fourier phase perturbation).
    Google's invisible SynthID mark lives in the pixels themselves and
    is trained to survive common edits, so these modes can only weaken
    it and must be verified per-file on the official detector.
    The research-backed stronger route (diffusion regeneration) is
    planned as v2 and needs a GPU.

Intended for content you generated yourself / own. Some jurisdictions
and platforms restrict removing AI labels; check the rules that apply
to you. Do not use this to misrepresent AI content as human-made.

Usage:
  python3 synthid_remover.py identify <image>
  python3 synthid_remover.py clean <image> [-o out.jpg] [--mode clean|light|deep]
  python3 synthid_remover.py batch <folder> --mode light
"""
import argparse
import io
import math
import os
import struct
import sys

import numpy as np
from PIL import Image, ImageFilter

MARKERS = [b"c2pa", b"JUMBF", b"caBX", b"APP11", b"SynthID", b"synthid",
           b"Made with Google AI", b"Made with AI", b"DigitalSourceType",
           b"trainedAlgorithmicMedia"]


def scan_markers(path):
    with open(path, "rb") as f:
        data = f.read()
    found = []
    for m in MARKERS:
        if m.lower() in data.lower():
            found.append(m.decode("ascii", "ignore"))
    return found, len(data)


def png_chunks(path):
    chunks = []
    with open(path, "rb") as f:
        data = f.read()
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        return chunks
    off = 8
    while off + 8 <= len(data):
        (length,) = struct.unpack(">I", data[off:off + 4])
        ctype = data[off + 4:off + 8].decode("ascii", "ignore")
        chunks.append(ctype)
        off += 12 + length
    return chunks


def identify(path):
    markers, size = scan_markers(path)
    img = Image.open(path)
    exif = img.getexif()
    print(f"File      : {path} ({size} bytes)")
    print(f"Format    : {img.format}  Size: {img.size}  Mode: {img.mode}")
    print(f"EXIF tags : {len(exif)}")
    for k, v in list(exif.items())[:10]:
        print(f"  {k}: {str(v)[:80]}")
    chunks = png_chunks(path)
    if chunks:
        print(f"PNG chunks: {', '.join(chunks)}")
    print(f"Markers   : {', '.join(markers) if markers else 'none found'}")
    print("Note: invisible SynthID has no local decoder; 'none found' only")
    print("means no metadata proxy. Verify on the official detector manually.")
    return markers


def psnr(a, b):
    a = np.asarray(a, dtype=np.float64)
    b = np.asarray(b, dtype=np.float64)
    mse = np.mean((a - b) ** 2)
    if mse == 0:
        return float("inf")
    return 20 * math.log10(255.0 / math.sqrt(mse))


def fourier_disrupt(arr, strength=0.35, seed=42):
    """Bounded mid-band phase perturbation per channel (experimental)."""
    rng = np.random.default_rng(seed)
    out = np.empty_like(arr)
    h, w = arr.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    cy, cx = h / 2, w / 2
    r = np.sqrt(((yy - cy) / max(cy, 1)) ** 2 + ((xx - cx) / max(cx, 1)) ** 2)
    band = (r > 0.08) & (r < 0.55)  # mid frequencies, keep DC + fine detail
    for c in range(arr.shape[2]):
        f = np.fft.fftshift(np.fft.fft2(arr[:, :, c]))
        mag, phase = np.abs(f), np.angle(f)
        noise = rng.normal(0, strength, phase.shape)
        new_phase = np.where(band, phase + noise, phase)
        # keep magnitude mostly; slight mid-band attenuation
        new_mag = np.where(band, mag * (1 - 0.15 * strength), mag)
        rec = np.fft.ifft2(np.fft.ifftshift(new_mag * np.exp(1j * new_phase)))
        out[:, :, c] = np.clip(np.real(rec), 0, 255)
    return out


def process(path, out_path, mode="light", quality=90, seed=42):
    img = Image.open(path).convert("RGB")
    original = img.copy()

    if mode in ("light", "deep"):
        w, h = img.size
        # slight resample round-trip breaks pixel-grid alignment
        img = img.resize((max(1, int(w * 0.99)), max(1, int(h * 0.99))), Image.LANCZOS)
        img = img.resize((w, h), Image.LANCZOS)
        # one JPEG recompression pass
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=92)
        buf.seek(0)
        img = Image.open(buf).convert("RGB")

    if mode == "deep":
        arr = np.asarray(img, dtype=np.float64)
        disrupted = fourier_disrupt(arr, strength=0.35, seed=seed)
        # blend back so the picture stays visually close
        blended = np.clip(0.55 * arr + 0.45 * disrupted, 0, 255).astype(np.uint8)
        img = Image.fromarray(blended)
        img = img.filter(ImageFilter.MedianFilter(size=3))
        rng = np.random.default_rng(seed)
        arr2 = np.asarray(img, dtype=np.float64)
        arr2 = np.clip(arr2 + rng.normal(0, 1.2, arr2.shape), 0, 255).astype(np.uint8)
        img = Image.fromarray(arr2)

    # rebuild container from raw pixels -> metadata/C2PA dropped
    ext = os.path.splitext(out_path)[1].lower()
    if ext in (".jpg", ".jpeg"):
        img.save(out_path, "JPEG", quality=quality)
    elif ext == ".webp":
        img.save(out_path, "WEBP", quality=quality)
    else:
        img.save(out_path, "PNG")
    return psnr(original, img)


def main():
    p = argparse.ArgumentParser(description="SynthID Remover v1 (experimental)")
    sub = p.add_subparsers(dest="cmd", required=True)

    pi = sub.add_parser("identify")
    pi.add_argument("image")

    pc = sub.add_parser("clean")
    pc.add_argument("image")
    pc.add_argument("-o", "--out", default=None)
    pc.add_argument("--mode", choices=["clean", "light", "deep"], default="light")
    pc.add_argument("--quality", type=int, default=90)

    pb = sub.add_parser("batch")
    pb.add_argument("folder")
    pb.add_argument("--mode", choices=["clean", "light", "deep"], default="light")

    args = p.parse_args()

    if args.cmd == "identify":
        identify(args.image)
    elif args.cmd == "clean":
        out = args.out
        if not out:
            base, ext = os.path.splitext(args.image)
            out = f"{base}-cleaned{ext if ext.lower() in ('.jpg', '.jpeg', '.png', '.webp') else '.jpg'}"
        before, _ = scan_markers(args.image)
        score = process(args.image, out, args.mode, args.quality)
        after, _ = scan_markers(out)
        print(f"Mode: {args.mode}  PSNR vs original: {score:.2f} dB")
        print(f"Markers before: {before or 'none'}")
        print(f"Markers after : {after or 'none'}")
        print(f"Saved: {out}")
    elif args.cmd == "batch":
        exts = (".jpg", ".jpeg", ".png", ".webp")
        files = [f for f in sorted(os.listdir(args.folder)) if f.lower().endswith(exts)]
        if not files:
            print("No images found.")
            return
        for f in files:
            src = os.path.join(args.folder, f)
            base, ext = os.path.splitext(src)
            out = f"{base}-cleaned{ext}"
            score = process(src, out, args.mode)
            print(f"{f} -> {os.path.basename(out)}  PSNR {score:.2f} dB")


if __name__ == "__main__":
    main()
