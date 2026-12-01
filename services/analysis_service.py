"""Genuine pixel-level image signal analysis service using Pillow.

Computes measurable image properties (dimensions, format, brightness, contrast,
sharpness/blur, edge density, and dominant colors) without claiming semantic
disaster or object detection.
"""

from __future__ import annotations

import colorsys
from io import BytesIO
from pathlib import Path
from typing import Any

from PIL import Image, ImageFilter, ImageOps, ImageStat, UnidentifiedImageError

from services.image_service import resolve_safe_upload_path

_LAPLACIAN_KERNEL = ImageFilter.Kernel(
    size=(3, 3),
    kernel=(0, 1, 0, 1, -4, 1, 0, 1, 0),
    scale=1,
    offset=128,
)

_ANALYSIS_MAX_DIMENSION = 512
_COLOR_SAMPLE_SIZE = (128, 128)
_EDGE_INTENSITY_THRESHOLD = 32


class ImageAnalysisError(Exception):
    """Raised when an image cannot be safely analyzed."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _describe_color_rgb(r: int, g: int, b: int) -> str:
    """Return a neutral, descriptive color name strictly from RGB/HSV values."""
    h, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
    if v < 0.16:
        return "Very Dark / Near Black"
    if s < 0.14:
        if v > 0.85:
            return "Near White / Bright Gray"
        if v > 0.50:
            return "Light Neutral Gray"
        return "Dark Neutral Gray"

    hue_deg = h * 360.0
    tone = "Dark " if v < 0.42 else ("Light " if v > 0.80 and s < 0.45 else "")
    if hue_deg < 18 or hue_deg >= 342:
        family = "Red"
    elif hue_deg < 45:
        family = "Orange / Amber"
    elif hue_deg < 70:
        family = "Yellow / Ochre"
    elif hue_deg < 165:
        family = "Green"
    elif hue_deg < 200:
        family = "Cyan / Teal"
    elif hue_deg < 255:
        family = "Blue"
    elif hue_deg < 295:
        family = "Violet / Indigo"
    else:
        family = "Magenta / Rose"
    return f"{tone}{family}".strip()


def _rate_brightness(mean_luminance: float) -> str:
    if mean_luminance < 64.0:
        return "Low Light / Dark"
    if mean_luminance <= 191.0:
        return "Balanced Exposure"
    return "Bright / High Exposure"


def _rate_contrast(stddev_luminance: float) -> str:
    if stddev_luminance < 25.0:
        return "Low Contrast"
    if stddev_luminance <= 55.0:
        return "Moderate Contrast"
    return "High Contrast"


def _rate_sharpness(laplacian_variance: float) -> str:
    if laplacian_variance < 60.0:
        return "Blurry / Low Focus Detail"
    if laplacian_variance < 250.0:
        return "Moderate Sharpness"
    return "Sharp / Crisp Detail"


def _rate_edge_density(edge_percent: float) -> str:
    if edge_percent < 4.0:
        return "Low Edge Detail"
    if edge_percent < 14.0:
        return "Moderate Edge Detail"
    return "High Edge / Texture Density"


def _extract_dominant_colors(rgb_img: Image.Image, max_colors: int = 5) -> list[dict[str, Any]]:
    """Extract top dominant colors using Pillow median-cut quantization."""
    sample = rgb_img.copy()
    sample.thumbnail(_COLOR_SAMPLE_SIZE, Image.Resampling.BILINEAR)
    quantized = sample.quantize(colors=max_colors, method=Image.Quantize.MEDIANCUT)

    palette = quantized.getpalette() or []
    color_counts = quantized.getcolors() or []
    total_pixels = sum(count for count, _idx in color_counts)
    if total_pixels <= 0:
        return []

    color_counts.sort(key=lambda item: item[0], reverse=True)
    dominant: list[dict[str, Any]] = []
    for count, palette_idx in color_counts[:max_colors]:
        base = palette_idx * 3
        if base + 2 >= len(palette):
            continue
        r, g, b = int(palette[base]), int(palette[base + 1]), int(palette[base + 2])
        dominant.append(
            {
                "hex": f"#{r:02X}{g:02X}{b:02X}",
                "rgb": [r, g, b],
                "percent": round((count / total_pixels) * 100.0, 1),
                "label": _describe_color_rgb(r, g, b),
            }
        )
    return dominant


def analyze_pil_image(
    img: Image.Image,
    image_format: str | None = None,
    size_bytes: int | None = None,
) -> dict[str, Any]:
    """Compute measurable signal properties from an open Pillow Image."""
    orientation = img.getexif().get(274, 1)
    oriented = ImageOps.exif_transpose(img) if orientation != 1 else img
    width, height = oriented.size
    if width <= 0 or height <= 0:
        raise ImageAnalysisError("Image must have positive dimensions.", status_code=400)

    fmt = (image_format or oriented.format or "UNKNOWN").upper()
    color_mode = oriented.mode
    aspect_ratio = round(width / height, 2)
    megapixels = round((width * height) / 1_000_000.0, 3)

    # Downscale before color conversion to avoid allocating multi-megapixel RGB buffers.
    work = oriented.copy()
    if width > _ANALYSIS_MAX_DIMENSION or height > _ANALYSIS_MAX_DIMENSION:
        work.thumbnail((_ANALYSIS_MAX_DIMENSION, _ANALYSIS_MAX_DIMENSION), Image.Resampling.BILINEAR)
    work_rgb = work if work.mode == "RGB" else work.convert("RGB")
    gray = work_rgb.convert("L")

    gray_stat = ImageStat.Stat(gray)
    mean_luminance = round(float(gray_stat.mean[0]), 1)
    brightness_percent = round((mean_luminance / 255.0) * 100.0, 1)

    stddev_luminance = round(float(gray_stat.stddev[0]), 1)
    contrast_score_percent = round(min(100.0, (stddev_luminance / 64.0) * 100.0), 1)

    laplacian_map = gray.filter(_LAPLACIAN_KERNEL)
    laplacian_variance = round(float(ImageStat.Stat(laplacian_map).var[0]), 1)

    edge_map = gray.filter(ImageFilter.FIND_EDGES)
    edge_hist = edge_map.histogram()
    total_edge_pixels = sum(edge_hist)
    strong_edge_pixels = sum(edge_hist[_EDGE_INTENSITY_THRESHOLD:])
    edge_density_percent = (
        round((strong_edge_pixels / total_edge_pixels) * 100.0, 1)
        if total_edge_pixels > 0
        else 0.0
    )

    dominant_colors = _extract_dominant_colors(work_rgb)

    return {
        "analysis_type": "pixel_signal_metrics",
        "detection_model_connected": False,
        "measurements": {
            "dimensions": {
                "width": width,
                "height": height,
                "format": fmt,
                "color_mode": color_mode,
                "aspect_ratio": aspect_ratio,
                "megapixels": megapixels,
                "size_bytes": size_bytes,
                "meaning": (
                    "Exact pixel resolution and file encoding of the image. Higher resolution "
                    "preserves finer visual detail for human review."
                ),
                "limitation": "Resolution alone does not confirm image authenticity, location, or time.",
            },
            "brightness": {
                "mean_luminance": mean_luminance,
                "percent": brightness_percent,
                "rating": _rate_brightness(mean_luminance),
                "meaning": (
                    "Average grayscale pixel intensity (0 = pure black, 255 = pure white). "
                    "Indicates overall exposure and visibility."
                ),
                "limitation": "Low or high brightness reflects lighting/exposure only, not smoke, fire, or weather.",
            },
            "contrast": {
                "stddev_luminance": stddev_luminance,
                "score_percent": contrast_score_percent,
                "rating": _rate_contrast(stddev_luminance),
                "meaning": (
                    "Standard deviation of pixel luminance across the frame. Measures separation "
                    "between dark shadows and bright highlights."
                ),
                "limitation": "Low contrast can result from fog, haze, camera settings, or uniform surfaces.",
            },
            "sharpness": {
                "laplacian_variance": laplacian_variance,
                "rating": _rate_sharpness(laplacian_variance),
                "meaning": (
                    "Variance of a 3x3 Laplacian high-pass filter response. Higher values indicate "
                    "crisper focus and finer pixel-to-pixel transitions."
                ),
                "limitation": "Measures optical focus/noise only; blur does not imply scene severity.",
            },
            "edge_density": {
                "edge_pixel_percent": edge_density_percent,
                "rating": _rate_edge_density(edge_density_percent),
                "meaning": (
                    "Percentage of sampled pixels exceeding a gradient edge threshold. Reflects "
                    "structural boundaries, textures, and fine detail density."
                ),
                "limitation": (
                    "High edge density captures any strong texture (foliage, rooftops, text, or "
                    "debris) and cannot classify structural damage."
                ),
            },
            "dominant_colors": {
                "colors": dominant_colors,
                "meaning": (
                    "Top color clusters extracted by median-cut quantization across the image, "
                    "showing approximate visual palette distribution."
                ),
                "limitation": (
                    "Color percentages describe pixel hues only and must not be interpreted as "
                    "floodwater, fire, smoke, or vegetation detection."
                ),
            },
        },
        "epistemic_notice": {
            "scope": (
                "Measured pixel-level image properties only. No object detection, semantic "
                "segmentation, or disaster-damage classification model is connected."
            ),
            "not_detected": (
                "This tool has NOT detected buildings, roads, floodwater, fire, vehicles, or people."
            ),
            "human_verification_required": (
                "Human verification by trained emergency personnel is required before making any "
                "operational, triage, or dispatch decisions."
            ),
        },
    }


def analyze_staged_image(
    upload_dir: str | Path,
    filename: str,
    allowed_formats: frozenset[str],
    max_pixels: int = 25_000_000,
) -> dict[str, Any]:
    """Safely open a staged temporary image and compute measurable properties."""
    try:
        file_path = resolve_safe_upload_path(upload_dir, filename)
    except ValueError as exc:
        raise ImageAnalysisError("Invalid image identifier.", status_code=400) from exc
    except FileNotFoundError as exc:
        raise ImageAnalysisError("Staged image not found.", status_code=404) from exc

    previous_max_pixels = Image.MAX_IMAGE_PIXELS
    Image.MAX_IMAGE_PIXELS = max_pixels
    try:
        raw_bytes = file_path.read_bytes()
        size_bytes = len(raw_bytes)
        with Image.open(BytesIO(raw_bytes)) as probe:
            detected_format = (probe.format or "").upper()
            probe.verify()

        if detected_format not in allowed_formats:
            raise ImageAnalysisError(
                "Unsupported image format. Only valid JPG and PNG images can be analyzed.",
                status_code=400,
            )

        with Image.open(BytesIO(raw_bytes)) as img:
            img.load()
            result = analyze_pil_image(
                img=img,
                image_format=detected_format,
                size_bytes=size_bytes,
            )
    except ImageAnalysisError:
        raise
    except Image.DecompressionBombError as exc:
        raise ImageAnalysisError(
            "Image dimensions exceed safe analysis limits.",
            status_code=400,
        ) from exc
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as exc:
        raise ImageAnalysisError(
            "Invalid or corrupted image file. Cannot perform analysis.",
            status_code=400,
        ) from exc
    finally:
        Image.MAX_IMAGE_PIXELS = previous_max_pixels

    result["stored_filename"] = filename
    return result
