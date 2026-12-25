"""Bounded room image processing. Only the normalized WebPs enter the room database."""
import base64
from io import BytesIO
from threading import BoundedSemaphore

_ENCODERS = BoundedSemaphore(2)


def encode(value):
    if not isinstance(value, str) or len(value) > 1398104:
        raise ValueError("chat_image_too_large")
    try:
        raw = base64.b64decode(value, validate=True)
    except ValueError as exc:
        raise ValueError("chat_image_invalid") from exc
    return _variants(raw, ((1280, 1024 * 1024), (240, 96 * 1024)))


def medium(original):
    return _variants(original, ((640, 1024 * 1024),))[0]


def _variants(raw, sizes):
    try:
        from PIL import Image, ImageOps
    except ImportError as exc:
        raise ValueError("chat_image_codec_unavailable") from exc
    if not _ENCODERS.acquire(blocking=False):
        raise ValueError("chat_image_busy")
    try:
        if len(raw) > 1024 * 1024:
            raise ValueError("chat_image_too_large")
        frames, durations = [], []
        with Image.open(BytesIO(raw), formats=("JPEG", "PNG", "WEBP")) as src:
            count = getattr(src, "n_frames", 1)
            if count > 1 and src.format != "WEBP":
                raise ValueError("chat_image_animation_unsupported")
            pixels = src.width * src.height
            if count > 60 or pixels > 16_000_000 or count * pixels > 32_000_000:
                raise ValueError("chat_image_too_large")
            loop = src.info.get("loop", 0)
            for index in range(count):
                src.seek(index)
                src.load()
                durations.append(src.info.get("duration", 0))
                if sum(durations) > 10_000:
                    raise ValueError("chat_image_too_long")
                frame = ImageOps.exif_transpose(src).convert("RGBA")
                frame.info.clear()
                frame.thumbnail((1280, 1280), Image.Resampling.LANCZOS)
                frames.append(frame)

        def render(edge, cap):
            for frame in frames:
                frame.thumbnail((edge, edge), Image.Resampling.LANCZOS)
            options = dict(save_all=True, append_images=frames[1:], loop=loop,
                           duration=durations) if count > 1 else {}
            for quality in (82, 55):
                out = BytesIO()
                frames[0].save(out, "WEBP", quality=quality, **options)
                if out.tell() <= cap:
                    return out.getvalue()
            raise ValueError("chat_image_too_large")

        return tuple(render(edge, cap) for edge, cap in sizes)
    except (OSError, ValueError, EOFError, SyntaxError, Image.DecompressionBombError) as exc:
        if isinstance(exc, ValueError) and str(exc).startswith("chat_image_"):
            raise
        raise ValueError("chat_image_invalid") from exc
    finally:
        _ENCODERS.release()
