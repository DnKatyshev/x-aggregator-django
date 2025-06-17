import base64
import io
from django.core.files.uploadedfile import InMemoryUploadedFile
from django.core.exceptions import ValidationError
import sys
import mimetypes


def base64_to_inmemory_file(base64_str, filename):
    try:
        if "base64," in base64_str:
            base64_str = base64_str.split("base64,")[1]
        decoded_file = base64.b64decode(base64_str)
    except (TypeError, ValueError):
        raise ValidationError("Invalid base64 file data")

    file_io = io.BytesIO(decoded_file)
    file_io.seek(0)
    content_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"

    uploaded_file = InMemoryUploadedFile(
        file=file_io,
        field_name='file',
        name=filename,
        content_type=content_type,
        size=sys.getsizeof(decoded_file),
        charset=None,
    )
    return uploaded_filAppealsApp/views.pye