"""RGB8 episode frames using NumPy and the standard library. Pillow is optional."""

import io
import struct
import zlib

import numpy as np

try:
    from PIL import Image
except ImportError:
    Image = None

_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def _chunk(tag, data):
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))


def encode(image):
    """Encode an HWC uint8 observation as a noninterlaced truecolor PNG."""
    if image.dtype != np.uint8 or image.ndim != 3 or image.shape[2] != 3:
        raise ValueError("Expected an RGB byte image")
    if Image is not None:
        stream = io.BytesIO()
        Image.fromarray(image).save(stream, format="PNG")
        return stream.getvalue()
    h, w, _ = image.shape
    header = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    rows = np.zeros((h, w * 3 + 1), dtype=np.uint8)
    rows[:, 1:] = image.reshape(h, -1)
    return (
        _SIGNATURE
        + _chunk(b"IHDR", header)
        + _chunk(b"IDAT", zlib.compress(rows.tobytes()))
        + _chunk(b"IEND", b"")
    )


def _unfilter(rows, width):
    """Reverse PNG scanline filters, including frames from older Pillow archives."""
    pixels = rows[:, 1:].reshape(len(rows), width, 3)
    for y, mode in enumerate(rows[:, 0]):
        row = pixels[y]
        if mode == 0:
            continue
        if mode == 1:
            np.cumsum(row, axis=0, dtype=np.uint8, out=row)
        elif mode == 2:
            if y:
                row += pixels[y - 1]
        elif mode in (3, 4):
            # Average and Paeth depend on the reconstructed pixel to the left.
            raw = memoryview(row).cast("B")
            above = memoryview(pixels[y - 1]).cast("B") if y else bytes(len(raw))
            for i in range(len(raw)):
                a, b, c = (raw[i - 3] if i >= 3 else 0), above[i], (above[i - 3] if i >= 3 else 0)
                if mode == 3:
                    predictor = (a + b) // 2
                else:
                    pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                    predictor = a if pa <= pb and pa <= pc else b if pb <= pc else c
                raw[i] = (raw[i] + predictor) & 255
        else:
            raise ValueError("Invalid RGB scanline filter")
    return pixels.copy()


def decode(data, shape, *, verify_only=False):
    """Validate dimensions and checksums before expanding a bounded RGB frame."""
    h, w, channels = shape
    size = h * (3 * w + 1)
    if channels != 3 or min(h, w) < 1 or size > 128_000_000 or not data.startswith(_SIGNATURE):
        raise ValueError("Invalid episode PNG or image dimensions")
    if Image is not None:
        with Image.open(io.BytesIO(data)) as image:
            if image.mode != "RGB" or image.size != (w, h):
                raise ValueError("Image dimensions do not match the episode camera")
            if verify_only:
                image.verify()
                return
            return np.array(image)
    offset = len(_SIGNATURE)
    compressed = bytearray()
    while offset + 12 <= len(data):
        n, tag = struct.unpack_from(">I4s", data, offset)
        end = offset + 8 + n
        if (
            end + 4 > len(data)
            or zlib.crc32(data[offset + 4 : end]) != struct.unpack_from(">I", data, end)[0]
        ):
            raise ValueError("Damaged episode PNG chunk")
        payload = data[offset + 8 : end]
        if offset == len(_SIGNATURE):
            if tag != b"IHDR" or payload != struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0):
                raise ValueError("Expected noninterlaced RGB8 matching the episode camera")
        elif tag == b"IDAT":
            compressed.extend(payload)
        elif tag == b"IEND":
            if n or end + 4 != len(data) or not compressed:
                raise ValueError("Invalid PNG end")
            if verify_only:
                return
            decoder = zlib.decompressobj()
            try:
                raw = decoder.decompress(compressed, size + 1)
            except zlib.error as exc:
                raise ValueError("Invalid PNG stream") from exc
            if not decoder.eof or decoder.unused_data or len(raw) != size:
                raise ValueError("Invalid PNG payload length")
            rows = np.frombuffer(bytearray(raw), dtype=np.uint8).reshape(h, -1)
            return _unfilter(rows, w)
        elif not tag[0] & 32:
            raise ValueError("Unexpected critical PNG chunk")
        offset = end + 4
    raise ValueError("Incomplete PNG")


def preview(pixels):
    if Image is None:
        stride = (max(pixels.shape[:2]) + 639) // 640
        return "png", encode(pixels[::stride, ::stride])
    picture = Image.fromarray(pixels)
    picture.thumbnail((640, 640))
    buffer = io.BytesIO()
    picture.save(buffer, format="JPEG", quality=86)
    return "jpeg", buffer.getvalue()
