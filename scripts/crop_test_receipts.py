"""Crop the photographed receipt test set without regenerating receipt content.

Dependencies: numpy, opencv-python, Pillow, pillow-heif.
Run --analyze first, review the temporary boundary sheets, then --export.
Coordinates refer to the EXIF-oriented image. HEIC decoding includes the same
in-memory JPEG conversion used for the reviewed crops (quality=95, subsampling=0).
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data/raw/testdata"
DEST = ROOT / "data/images"
REVIEW = ROOT / "tmp/receipt_review"
PLAN = ROOT / "data/metadata/crop_manifest.json"

# Reviewed limits exclude the laptop above some receipts. These are image
# coordinates, not inferred receipt contents. All other images use full height.
LIMITS = {
    "IMG_0575": (0.025, 1), "IMG_0576": (0.028, 1),
    "IMG_0577": (0.038, 1), "IMG_0578": (0.020, 1),
    "IMG_0579": (0.065, 1), "IMG_0581": (0.070, 1),
    "IMG_0583": (0.125, 0.945), "IMG_0584": (0.115, 0.910),
    "IMG_0585": (0.115, 0.825), "IMG_0586": (0, 0.980),
    "IMG_0588": (0, 0.985), "IMG_0589": (0.010, 1),
    "IMG_0590": (0.012, 1), "IMG_0591": (0.060, 1),
    "IMG_0592": (0.025, 1), "IMG_0593": (0.012, 1),
    "IMG_0623": (0.024, 1), "IMG_0630": (0.013, 1),
    "IMG_0648": (0.075, 0.980), "IMG_0669": (0.135, 0.985),
    "IMG_0672": (0.280, 0.870),
}

# The blue border of this Costco receipt blends into the reflected desk light.
# Visually reviewed outer-edge positions, expressed as fractions of image width.
RIGHT_LIMITS = {"IMG_0600": (0.713, 0.773)}


def read_image(path: Path) -> Image.Image:
    if path.suffix.lower() == ".heic":
        import pillow_heif
        pillow_heif.register_heif_opener()
        with Image.open(path) as original:
            image = ImageOps.exif_transpose(original).convert("RGB")
            options = {}
            if original.info.get("icc_profile"):
                options["icc_profile"] = original.info["icc_profile"]
            stream = io.BytesIO()
            image.save(stream, format="JPEG", quality=95, subsampling=0, **options)
        stream.seek(0)
        with Image.open(stream) as converted:
            return converted.copy()
    with Image.open(path) as image:
        return image.convert("RGB")


def read_rgb(path: Path) -> np.ndarray:
    return np.array(read_image(path))


def thumbnail(array: np.ndarray, height: int = 1200) -> np.ndarray:
    h, w = array.shape[:2]
    return cv2.resize(array, (round(w * height / h), height), interpolation=cv2.INTER_AREA)


def edge_path(score: np.ndarray) -> np.ndarray:
    """Find a continuous vertical paper edge, penalizing abrupt lateral jumps."""
    h, w = score.shape
    total = score[0].copy()
    back = np.zeros((h, w), np.int8)
    shifts = range(-3, 4)
    for y in range(1, h):
        options = []
        for shift in shifts:
            candidate = np.roll(total, shift) - abs(shift) * 0.5
            if shift > 0:
                candidate[:shift] = -1e6
            elif shift < 0:
                candidate[shift:] = -1e6
            options.append(candidate)
        options = np.stack(options)
        best = options.argmax(axis=0)
        back[y] = best - 3
        total = options[best, np.arange(w)] + score[y]
    path = np.empty(h, np.int32)
    path[-1] = total.argmax()
    for y in range(h - 1, 0, -1):
        path[y - 1] = path[y] - back[y, path[y]]
    return path


def detect(rgb: np.ndarray, name: str) -> tuple[np.ndarray, dict]:
    small = thumbnail(rgb)
    h, w = small.shape[:2]
    top_fraction, bottom_fraction = LIMITS.get(name, (0, 1))
    y0, y1 = round(top_fraction * (h - 1)), round(bottom_fraction * (h - 1))
    hsv = cv2.cvtColor(small, cv2.COLOR_RGB2HSV).astype(np.float32)
    gray = cv2.cvtColor(small, cv2.COLOR_RGB2GRAY).astype(np.float32)
    paper = gray - 0.35 * hsv[:, :, 1]
    paper = cv2.GaussianBlur(paper, (9, 31), 0)
    padded = np.pad(paper, ((0, 0), (8, 8)), constant_values=0)
    gradient = (padded[:, 16:] - padded[:, :-16]) / 8
    rows = gradient[y0:y1 + 1]
    # Receipts in this set are approximately vertical, photographed near center.
    split = int(w * 0.48)
    left = edge_path(rows[:, :split])
    right_start = int(w * 0.50)
    # Do not let the artificial padded image border compete with paper edges.
    # The right paper edge is visible in every photograph in this batch.
    right = edge_path(-rows[:, right_start:w-12]) + right_start
    ys = np.arange(y0, y1 + 1, dtype=np.float32)
    # Robustly fit the two long sides, using their central portions to avoid
    # fingers, folded corners and top/bottom boundaries.
    core = slice(int(len(ys) * .12), int(len(ys) * .88))
    def fit_outer(xs: np.ndarray, side: str) -> tuple[float, float]:
        points = np.column_stack((ys[core], xs[core])).astype(np.float32)
        vy, vx, ycenter, xcenter = cv2.fitLine(points, cv2.DIST_HUBER, 0, .01, .01).ravel()
        slope = float(vx / vy)
        slope = float(np.clip(slope, -.22, .22))
        intercept = float(xcenter - slope * ycenter)
        residual = xs - (ys * slope + intercept)
        # Use outer bounds: folded paper corners remain in the crop.
        offset = np.percentile(residual, 1 if side == "left" else 99)
        margin = max(3, w * .005)
        intercept += float(offset) + (-margin if side == "left" else margin)
        return slope, intercept
    lm, lb = fit_outer(left, "left")
    rm, rb = fit_outer(right, "right")
    quad = np.array([
        [lm*y0+lb, y0], [rm*y0+rb, y0],
        [rm*y1+rb, y1], [lm*y1+lb, y1],
    ], dtype=np.float32)
    quad[:, 0] = np.clip(quad[:, 0], 0, w - 1)
    if name in RIGHT_LIMITS:
        quad[1, 0] = RIGHT_LIMITS[name][0] * (w - 1)
        quad[2, 0] = RIGHT_LIMITS[name][1] * (w - 1)
    quad *= np.array([(rgb.shape[1]-1)/(w-1), (rgb.shape[0]-1)/(h-1)], np.float32)
    info = {
        "source_size": [rgb.shape[1], rgb.shape[0]],
        "boundary_method": "continuous color-gradient edges; conservative side-line fit",
        "top_bottom_limits": [top_fraction, bottom_fraction],
        "source_reaches_frame_top": top_fraction == 0,
        "source_reaches_frame_bottom": bottom_fraction == 1,
        "reviewed_right_edge_override": name in RIGHT_LIMITS,
    }
    return quad, info


def font(size: int):
    return ImageFont.truetype("C:/Windows/Fonts/arial.ttf", size)


def sheet(images: list[tuple[str, Image.Image]], path: Path, per_page: int = 20):
    for start in range(0, len(images), per_page):
        group = images[start:start + per_page]
        result = Image.new("RGB", (1500, 440 * ((len(group)+4)//5)), "#e5e7eb")
        draw = ImageDraw.Draw(result)
        for offset, (name, original) in enumerate(group):
            image = original.copy()
            image.thumbnail((288, 400))
            x, y = offset % 5 * 300, offset // 5 * 440
            result.paste(image, (x + (300-image.width)//2, y+30))
            draw.text((x+8, y+4), name, font=font(20), fill="black")
        result.save(path.with_name(f"{path.stem}-{start//per_page+1:02}.jpg"), quality=92)


def analyze():
    REVIEW.mkdir(parents=True, exist_ok=True)
    PLAN.parent.mkdir(parents=True, exist_ok=True)
    entries, overlays = [], []
    sources = sorted(p for p in SOURCE.iterdir() if p.suffix.lower() == ".heic")
    if not sources:
        raise RuntimeError(f"No HEIC sources found in {SOURCE}")
    for index, source in enumerate(sources, 1):
        rgb = read_rgb(source)
        quad, info = detect(rgb, source.stem)
        entry = {"source": source.relative_to(ROOT).as_posix(),
                 "output": f"photo_{source.stem}.jpg",
                 "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                 "quad": quad.round(2).tolist(), **info}
        entries.append(entry)
        preview = thumbnail(rgb, 800)
        points = quad * [preview.shape[1]/rgb.shape[1], preview.shape[0]/rgb.shape[0]]
        cv2.polylines(preview, [points.astype(np.int32)], True, (0, 255, 100), 4)
        overlays.append((source.stem, Image.fromarray(preview)))
        if index % 20 == 0:
            print(f"Analyzed {index} photographs", flush=True)
    PLAN.write_text(json.dumps({"jpeg_quality": 95, "entries": entries}, indent=2), encoding="utf-8")
    sheet(overlays, REVIEW / "boundaries.jpg")
    print(f"Saved {len(entries)} crop boundaries to {PLAN}", flush=True)


def export():
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    DEST.mkdir(parents=True, exist_ok=True)
    for index, entry in enumerate(plan["entries"], 1):
        source = ROOT / entry["source"]
        if hashlib.sha256(source.read_bytes()).hexdigest() != entry["source_sha256"]:
            raise RuntimeError(f"Source changed since boundary review: {source}")
        source_image = read_image(source)
        rgb = np.array(source_image)
        quad = np.array(entry["quad"], dtype=np.float32)
        width = round(max(np.linalg.norm(quad[1]-quad[0]), np.linalg.norm(quad[2]-quad[3]))) + 1
        height = round(max(np.linalg.norm(quad[3]-quad[0]), np.linalg.norm(quad[2]-quad[1]))) + 1
        target = np.array([[0, 0], [width-1, 0], [width-1, height-1], [0, height-1]], np.float32)
        transform = cv2.getPerspectiveTransform(quad, target)
        cropped = cv2.warpPerspective(rgb, transform, (width, height), flags=cv2.INTER_CUBIC,
                                      borderMode=cv2.BORDER_CONSTANT, borderValue=(255,255,255))
        destination = DEST / entry["output"]
        metadata = {}
        if source_image.info.get("icc_profile"):
            metadata["icc_profile"] = source_image.info["icc_profile"]
        Image.fromarray(cropped).save(destination, quality=95, subsampling=0, **metadata)
        with Image.open(destination) as check:
            check.load()
            assert check.size == (width, height) and check.format == "JPEG"
        entry["output_size"] = [width, height]
        entry["output_sha256"] = hashlib.sha256(destination.read_bytes()).hexdigest()
        if index % 20 == 0:
            print(f"Exported and decoded {index} crops", flush=True)
    PLAN.write_text(json.dumps(plan, indent=2), encoding="utf-8")
    print(f"Exported {len(plan['entries'])} cropped JPGs to {DEST}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--analyze", action="store_true")
    parser.add_argument("--export", action="store_true")
    args = parser.parse_args()
    if args.analyze:
        analyze()
    if args.export:
        export()
    if not (args.analyze or args.export):
        parser.error("Specify --analyze and/or --export")
