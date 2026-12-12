"""Explicit, reproducible image variants. The selected canvas is the preview."""
from PIL import Image, ImageOps

PROFILES = {"original", "contrast", "padded", "upscale"}


def prepare_image(image, profile="original"):
    if profile not in PROFILES:
        raise ValueError("Unknown image preparation option.")
    image = image.convert("RGB")
    if profile == "contrast":
        return ImageOps.autocontrast(ImageOps.grayscale(image), cutoff=1).convert("RGB")
    if profile == "padded":
        # White margin changes normalized layout positions; keep it opt-in.
        return ImageOps.expand(image, border=max(16, round(min(image.size) * .15)), fill="white")
    if profile == "upscale" and max(image.size) < 2560:
        factor = min(2, 2560 / max(image.size))
        return image.resize(tuple(round(n * factor) for n in image.size), Image.Resampling.LANCZOS)
    return image
