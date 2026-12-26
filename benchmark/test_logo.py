"""Run with: pytest -q test_logo.py. The first run downloads the reference logos; after that it works offline."""
from pathlib import Path

import cv2
import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFont

from reader import logo, ocr, rules

HERE = Path(__file__).parent


@pytest.fixture(scope="module", autouse=True)
def library(): logo.fetch()


def page(file, height=80, paper=(255, 255, 255), ink=None):
    """A page with some text and one logo at (600, 300)."""
    p = Image.new("RGB", (1400, 990), paper)
    ImageDraw.Draw(p).text((200, 120), "Certificate of Completion", font=ImageFont.load_default(48), fill=ink or (40, 40, 40))
    mark = Image.open(logo._png(file)).convert("RGBA")
    mark = mark.crop(mark.getchannel("A").getbbox())
    mark = mark.resize((round(mark.width * height / mark.height), height), Image.LANCZOS)
    if ink:
        mark = Image.merge("RGBA", [Image.new("L", mark.size, v) for v in ink] + [mark.getchannel("A")])
    p.paste(mark, (600, 300), mark)
    return p


def warp(p, corners):
    w, h = p.size
    m = cv2.getPerspectiveTransform(np.float32([[0, 0], [w, 0], [w, h], [0, h]]), np.float32(corners))
    return Image.fromarray(cv2.warpPerspective(np.array(p), m, (w, h), flags=cv2.INTER_AREA, borderValue=(110, 100, 90)))


DAMAGE = {
    "none": lambda p: p,
    "blur": lambda p: Image.fromarray(cv2.GaussianBlur(np.array(p), (0, 0), 1.5)),
    "jpeg": lambda p: Image.fromarray(cv2.imdecode(cv2.imencode(".jpg", np.array(p), [cv2.IMWRITE_JPEG_QUALITY, 25])[1], 1)),
    "tilt": lambda p: p.rotate(6, Image.BICUBIC, fillcolor="white"),
    "photo": lambda p: warp(p, [(60, 40), (1340, 90), (1390, 960), (20, 900)]),
}
ALL = [(seen, provider, own, file) for seen, provider, own, files in logo.LOGOS for file in files]


@pytest.mark.parametrize("damage", DAMAGE)
@pytest.mark.parametrize("seen,provider,own,file", ALL, ids=[a[3] for a in ALL])
def test_finds_the_logo_and_nothing_else(seen, provider, own, file, damage):
    found = logo.find(DAMAGE[damage](page(file)))
    assert [(f["seen"], f["provider"], f["own"]) for f in found] == [(seen, provider, own)]


@pytest.mark.parametrize("file", ["lobehub/anthropic", "lobehub/aws", "simple-icons/cloudbees", "simple-icons/nvidia", "simple-icons/redhat", "simple-icons/dynatrace"])
def test_white_on_dark_and_small(file):
    assert len(logo.find(page(file, paper=(25, 35, 60), ink=(255, 255, 255)))) == 1
    assert len(logo.find(page(file, height=30))) == 1


def test_box_and_product_logos():
    f = logo.find(page("simple-icons/jenkins", height=120))[0]
    assert f["provider"] == "CloudBees" and "Jenkins product logo" in f["how"] and f["score"] <= logo.PRODUCT_WEIGHT
    assert abs(f["box"][0] - 600) < 5 and abs(f["box"][1] - 300) < 5 and abs(f["box"][3] - 120) < 8


def test_four_squares_need_the_right_colours():
    assert not logo.find(page("lobehub/microsoft-color", ink=(60, 60, 60)))


def test_seals_stars_boxes_and_letters_are_not_logos():
    p = Image.new("RGB", (1400, 990), "white")
    d = ImageDraw.Draw(p)
    star = lambda n, x, y, r, inner: [(x + (r if k % 2 == 0 else r * inner) * np.sin(np.pi * k / n), y - (r if k % 2 == 0 else r * inner) * np.cos(np.pi * k / n)) for k in range(2 * n)]
    for i, (n, inner) in enumerate([(5, .4), (6, .55), (8, .5), (12, .3), (16, .85), (24, .9)]):
        d.polygon(star(n, 150 + 200 * i, 130, 70, inner), fill=(150, 110, 40))
        d.ellipse((80 + 200 * i, 260, 220 + 200 * i, 400), outline=(30, 60, 120), width=4 + 4 * i)
        d.polygon(star(n, 150 + 200 * i, 330, 40, inner), fill=(30, 60, 120))
        d.rectangle((80 + 200 * i, 450, 180 + 30 * i + 200 * i, 550), fill=(40, 40, 40) if i % 2 else None, outline=(40, 40, 40), width=3)
        d.ellipse((80 + 200 * i, 600, 220 + 200 * i, 740), fill=(200, 30, 30))
        d.text((150 + 200 * i, 670), "AIOWKD"[i], font=ImageFont.load_default(90), fill="white", anchor="mm")
        d.text((80 + 200 * i, 800), ["AI", "aws", "O0", "cb", "&", "AA"][i], font=ImageFont.load_default(90), fill="black")
    assert logo.find(p) == []


@pytest.mark.parametrize("folder", ["samples", "samples-blind"])
def test_no_logo_on_pages_without_logos(folder):
    for path in sorted((HERE / folder).iterdir()):
        for image, p in zip(ocr.pages(path), ocr.read(path)["pages"]):
            assert logo.find(image.rotate(p["turn"], expand=True)) == [], path.name


def test_every_provider_is_covered_except_workato():
    assert {c["provider"] for c in rules.CATALOG} - {provider for _, provider, *_ in logo.LOGOS} == {"Workato"}
