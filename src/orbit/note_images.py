"""Import local images into a notebook and render only managed attachments."""
import hashlib
import io
import re
from pathlib import Path

import gi

gi.require_version('Gdk', '4.0')
gi.require_version('GdkPixbuf', '2.0')
from gi.repository import Gdk, GdkPixbuf, GLib  # noqa: E402


def _png(value):
    if isinstance(value, Gdk.Texture):
        return value.save_to_png_bytes().get_data()
    data = value.read_bytes() if isinstance(value, Path) else value
    try:
        image = Gdk.Texture.new_from_bytes(GLib.Bytes.new(data))
        return image.save_to_png_bytes().get_data()
    except GLib.Error:
        # Additional formats such as SVG (librsvg) and TIFF (Pillow).
        try:
            stream = GdkPixbuf.PixbufLoader()
            stream.write(data)
            stream.close()
            return stream.get_pixbuf().save_to_bufferv('png', [], [])[1]
        except GLib.Error:
            try:
                from PIL import Image, ImageOps
                with Image.open(io.BytesIO(data)) as image:
                    out = io.BytesIO()
                    ImageOps.exif_transpose(image).convert('RGBA').save(out, format='PNG')
                    return out.getvalue()
            except Exception as exc:
                raise ValueError('Unsupported image') from exc


def import_image(root, value):
    data = _png(value)
    name = 'images/' + hashlib.sha256(data).hexdigest()[:24] + '.png'
    path = root / name
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if not path.is_file():
        GLib.file_set_contents_full(str(path), data, GLib.FileSetContentsFlags.CONSISTENT, 0o600)
    return name


def thumbnail(root, name, width, height):
    if not re.fullmatch(r'images/[a-f0-9]{24}\.png', name):
        return None
    path = str(root / name)
    try:
        info = GdkPixbuf.Pixbuf.get_file_info(path)
        if not info[0]:
            return None
        pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(path, min(info[1], width), min(info[2], height), True)
        return Gdk.Texture.new_for_pixbuf(pixbuf)
    except GLib.Error:
        return None
