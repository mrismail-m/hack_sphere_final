"""Validate and normalize inbound bytes before media providers are invoked."""

from io import BytesIO

from PIL import Image, ImageOps, UnidentifiedImageError

from backend.app.config import thresholds


def prepare_media(data: bytes | None, mime: str | None) -> tuple[bytes, str]:
    if not data or not mime:
        raise ValueError("Missing media")
    mime = mime.split(";", 1)[0].lower()
    if mime in {"audio/ogg", "audio/webm"}:
        signature = b"OggS" if mime == "audio/ogg" else b"\x1a\x45\xdf\xa3"
        if len(data) > 16 * 1024 * 1024 or not data.startswith(signature):
            raise ValueError("Invalid audio")
        return data, mime

    format_by_mime = {"image/jpeg": "JPEG", "image/png": "PNG"}
    if mime not in format_by_mime or len(data) > thresholds()["media"]["max_image_mb"] * 1024 * 1024:
        raise ValueError("Invalid image")
    try:
        with Image.open(BytesIO(data)) as source:
            if source.format != format_by_mime[mime] or source.width * source.height > 24_000_000:
                raise ValueError("Image type or dimensions are unsupported")
            image = ImageOps.exif_transpose(source).convert("RGB")
            image.thumbnail((1800, 1800))
            fresh = Image.new("RGB", image.size)
            fresh.paste(image)
            output = BytesIO()
            fresh.save(output, format="JPEG", quality=88)
            return output.getvalue(), "image/jpeg"
    except (OSError, UnidentifiedImageError, Image.DecompressionBombError) as exc:
        raise ValueError("Unreadable image") from exc
