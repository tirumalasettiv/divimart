"""Turns an uploaded picture into a safe one: right way up, no hidden data, a sensible size."""

from dataclasses import dataclass
from io import BytesIO

from PIL import Image, ImageOps, UnidentifiedImageError

from divimart.core.errors import ApiError

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
PRODUCT_WIDTHS = (320, 640, 1080)
_MAX_PIXELS = 40_000_000
_MAX_PRIVATE_SIDE = 1600
_FORMATS = ("JPEG", "PNG", "WEBP")
_MIN_INK_PIXELS = 150


class PictureRefused(ApiError):
    status, code = 422, "picture_refused"
    title_en = "That picture can't be used. Please take it again."
    title_te = "ఆ చిత్రం పనిచేయదు. దయచేసి మళ్లీ తీయండి."


@dataclass(frozen=True)
class Picture:
    body: bytes
    width: int
    height: int


def _open(raw: bytes) -> Image.Image:
    try:
        image = Image.open(BytesIO(raw), formats=_FORMATS)
        # Read from the header, before a small file can unpack into gigabytes.
        if image.width * image.height > _MAX_PIXELS:
            raise PictureRefused
        upright = ImageOps.exif_transpose(image)
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError) as exc:
        raise PictureRefused from exc
    if upright.mode in ("RGBA", "LA", "P"):
        # Transparent ink on nothing would turn black.
        layer = upright.convert("RGBA")
        paper = Image.new("RGBA", layer.size, "white")
        upright = Image.alpha_composite(paper, layer)
    return upright.convert("RGB")


def _encode(image: Image.Image) -> Picture:
    # Only the pixels are written: no camera data and no location.
    buffer = BytesIO()
    image.save(buffer, "WEBP", quality=80)
    return Picture(buffer.getvalue(), image.width, image.height)


def private_picture(raw: bytes) -> Picture:
    image = _open(raw)
    image.thumbnail((_MAX_PRIVATE_SIDE, _MAX_PRIVATE_SIDE))
    return _encode(image)


def product_pictures(raw: bytes) -> dict[int, Picture]:
    """One per width. A small original is not enlarged."""
    image = _open(raw)
    pictures = {}
    for width in PRODUCT_WIDTHS:
        copy = image.copy()
        copy.thumbnail((width, width * 4))
        pictures[width] = _encode(copy)
    return pictures


def is_blank_signature(raw: bytes) -> bool:
    """True for an empty pad or a single dot."""
    grey = _open(raw).convert("L")
    grey.thumbnail((400, 400))
    histogram = grey.histogram()
    return sum(histogram[:160]) < _MIN_INK_PIXELS
