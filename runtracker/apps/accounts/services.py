import io
import uuid

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from PIL import Image, ImageOps

User = get_user_model()
MAX_UPLOAD_BYTES = 3 * 1024 * 1024


def sanitize_image(uploaded):
    """Validate and RE-ENCODE an uploaded image (strips EXIF/GPS metadata and any
    embedded payloads). Returns a ContentFile with a random name."""
    if uploaded.size > MAX_UPLOAD_BYTES:
        raise ValidationError("Image must be 3 MB or smaller.")
    try:
        img = Image.open(uploaded)
        img.verify()
        uploaded.seek(0)
        img = Image.open(uploaded)
        if img.format not in ("JPEG", "PNG", "WEBP"):
            raise ValidationError("Only JPEG, PNG or WebP images are allowed.")
        img = ImageOps.exif_transpose(img)
        img = img.convert("RGB")
    except ValidationError:
        raise
    except Exception:
        raise ValidationError("Upload a valid image file.")
    img.thumbnail((512, 512))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    return ContentFile(buf.getvalue(), name=f"{uuid.uuid4().hex}.jpg")


def set_account_active(user, active: bool):
    user.is_active = active
    user.save(update_fields=["is_active"])
