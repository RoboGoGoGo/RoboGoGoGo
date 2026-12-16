"""Core install and RGB interoperability checks."""

import io
import tomllib
from pathlib import Path

import numpy as np
import pytest

from robogogogo.workbench import rgb_png


def test_core_metadata():
    project = tomllib.loads((Path(__file__).parents[1] / "pyproject.toml").read_text())["project"]
    assert [dep.split(" @ ")[0] for dep in project["dependencies"]] == ["robophysics"]


def test_core_frames_round_trip(monkeypatch):
    monkeypatch.setattr(rgb_png, "Image", None)
    pixels = np.arange(60, dtype=np.uint8).reshape(4, 5, 3)
    mime, data = rgb_png.preview(pixels)
    assert mime == "png"
    np.testing.assert_array_equal(rgb_png.decode(data, pixels.shape), pixels)
    with pytest.raises(ValueError):
        rgb_png.decode(data, (5, 4, 3))
    with pytest.raises(ValueError):
        rgb_png.decode(data[:-1], pixels.shape)
    modified = bytearray(data)
    modified[42] ^= 1
    with pytest.raises(ValueError):
        rgb_png.decode(modified, pixels.shape)


def test_pillow_and_core_can_exchange_episodes(monkeypatch):
    pil = pytest.importorskip("PIL.Image")
    monkeypatch.setattr(rgb_png, "Image", None)
    image = np.random.default_rng(7).integers(0, 256, (55, 70, 3), dtype=np.uint8)
    image[18:40] = image[17]
    reference = io.BytesIO()
    pil.fromarray(image).save(reference, format="PNG")
    np.testing.assert_array_equal(rgb_png.decode(reference.getvalue(), image.shape), image)
    with pil.open(io.BytesIO(rgb_png.encode(image))) as restored:
        np.testing.assert_array_equal(np.asarray(restored), image)
