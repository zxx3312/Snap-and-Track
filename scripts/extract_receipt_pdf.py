"""Extract receipt images from PDF pages to data/images (Pillow and pypdf).

The source PDF is retained. Exact repeated images share one JPG and retain both
page references. No rendering, rescaling, OCR or added page margins.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from PIL import Image
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]


def extract(source: Path, output: Path, manifest_path: Path):
    reader = PdfReader(source)
    output.mkdir(parents=True, exist_ok=True)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    targets = [output / f"pdf_page_{number:03}.jpg" for number in range(1, len(reader.pages)+1)]
    if any(path.exists() for path in targets):
        raise FileExistsError("PDF JPG outputs already exist; refusing to overwrite.")
    entries, pixel_hashes = [], {}
    for number, (page, target) in enumerate(zip(reader.pages, targets), 1):
        images = list(page.images)
        if len(images) != 1 or (page.extract_text() or "").strip() or page.rotation:
            raise ValueError(f"Page {number} is not an unrotated single-image receipt page.")
        image = images[0].image.convert("RGB")
        pixel_hash = hashlib.sha256(image.tobytes()).hexdigest()
        if pixel_hash in pixel_hashes:
            target = targets[pixel_hashes[pixel_hash]-1]
        else:
            options = {}
            if image.info.get("icc_profile"):
                options["icc_profile"] = image.info["icc_profile"]
            with target.open("xb") as stream:
                image.save(stream, format="JPEG", quality=95, subsampling=0, **options)
        with Image.open(target) as check:
            check.load()
            assert check.format == "JPEG" and check.size == image.size and check.mode == "RGB"
        entry = {
            "page": number, "output": target.name, "size": list(image.size),
            "source_pixels_sha256": pixel_hash,
            "output_sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
        }
        if pixel_hash in pixel_hashes:
            entry["exact_duplicate_of_page"] = pixel_hashes[pixel_hash]
        else:
            pixel_hashes[pixel_hash] = number
        entries.append(entry)
        if number % 10 == 0:
            print(f"Extracted and verified {number}/{len(reader.pages)} PDF images", flush=True)
    manifest = {
        "source": source.relative_to(ROOT).as_posix(),
        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "page_count": len(reader.pages), "unique_image_count": len(pixel_hashes),
        "output_directory": output.relative_to(ROOT).as_posix(),
        "jpeg_quality": 95, "jpeg_subsampling": 0,
        "method": "embedded RGB images at native resolution; exact repeated pages share one JPG",
        "entries": entries,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Completed {len(pixel_hashes)} JPGs from {len(entries)} pages; {len(entries)-len(pixel_hashes)} exact repeated pages.", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    default_source = ROOT/"data/raw/testset.pdf"
    if not default_source.exists():
        default_source = ROOT/"data/testset.pdf"
    parser.add_argument("--source", type=Path, default=default_source)
    parser.add_argument("--output", type=Path, default=ROOT/"data/images")
    parser.add_argument("--manifest", type=Path, default=ROOT/"data/metadata/pdf_manifest.json")
    args = parser.parse_args()
    extract(args.source.resolve(), args.output.resolve(), args.manifest.resolve())
