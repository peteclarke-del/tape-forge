"""The documents: their links, their pictures, and what the guide's own reader makes of them."""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
MANUAL = ROOT / "src/tapeforge/guide/manual.md"
IMAGES = MANUAL.parent / "images"
DOCUMENTS = (ROOT / "README.md", ROOT / "docs/computers.md", MANUAL)


@pytest.mark.parametrize("path", DOCUMENTS, ids=lambda path: path.name)
def test_links_and_pictures_exist(path):
    targets = re.findall(r"\]\(([^)#]+)[^)]*\)", path.read_text())
    assert not [target for target in targets if "://" not in target and not (path.parent / target).exists()]


def test_every_picture_is_used_and_has_a_dark_version():
    text = "".join(path.read_text() for path in DOCUMENTS)
    for picture in IMAGES.glob("*.png"):
        light = picture.with_stem(picture.stem.removesuffix("-dark"))
        assert f"images/{light.name}" in text, picture.name
        assert light.with_stem(f"{light.stem}-dark").exists(), picture.name


def test_the_window_can_read_the_guide():
    pytest.importorskip("gi")
    try:
        from tapeforge.ui import guide
    except (ImportError, ValueError):
        pytest.skip("GTK 4 and libadwaita are not installed")
    topics = guide.topics(MANUAL.read_text())
    assert len(topics) == MANUAL.read_text().count("\n## ")
    for _title, blocks in topics:
        for kind, content in blocks:
            if kind == "table":
                assert len({len(row) for row in content}) == 1
            if kind == "text":
                assert not re.search(r"[*`|]|\]\(|^#|^- ", re.sub("<[^>]*>", "", guide.markup(content)))
