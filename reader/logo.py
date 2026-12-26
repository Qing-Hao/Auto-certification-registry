"""Finds provider logos on a page, for certificates that show the provider only as a logo.

Free and local. Reference logos come from three free npm packages, fetched once into .cache/logos/:

    python -m reader.logo

How it works: outline every logo-sized mark on the page, turn each into a map of how much every
point differs from its background (so colours and light-on-dark don't matter), line it up with each
reference logo, and keep it only if the two are nearly the same.
"""
import base64, functools, hashlib, io, tarfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

CACHE = Path(__file__).parent.parent / ".cache" / "logos"
PACKAGES = {  # pinned versions with npm's own checksums
    "simple-icons": ("https://registry.npmjs.org/simple-icons/-/simple-icons-16.41.0.tgz", "29nOUWjDlGmcPn2IOPbYRsvDDPnQgtI3WHv2Fm/BD4eVe8rtdf+h07v4rAEco0B/jx9H3vsFjPbKZzrbzs/xbQ=="),
    "devicon": ("https://registry.npmjs.org/devicon/-/devicon-2.18.0.tgz", "jmLZPdTfO9d0GlnTX8Qw2SxZj71My6WAVEZtgmWErVju/uSUqmk2hxKzXo9Pw7IfqV9PEwcOKrywZA1etryRPA=="),
    "lobehub": ("https://registry.npmjs.org/@lobehub/icons-static-svg/-/icons-static-svg-1.107.0.tgz", "eCcev8PGmtOMm67S/bzLHM/XH9XOMbdv5PW8h2gfpT7O81DbD+dz+91+I5P9YPS1HdLXViXFsHZH/jUBBvJNcA=="),
}
# What is seen, the provider it implies, whether it is the provider's own logo, and the files to compare with.
# Workato is in none of the packages, so its logo can't be recognised.
LOGOS = [
    ("Anthropic", "Anthropic", True, ["lobehub/anthropic"]),
    ("AWS", "Amazon Web Services", True, ["lobehub/aws", "lobehub/aws-color", "lobehub/aws-brand", "lobehub/aws-brand-color"]),
    ("CloudBees", "CloudBees", True, ["simple-icons/cloudbees"]),
    ("CNCF", "Cloud Native Computing Foundation", True, ["simple-icons/cncf"]),
    ("Dynatrace", "Dynatrace", True, ["simple-icons/dynatrace", "devicon/dynatrace/dynatrace-original", "devicon/dynatrace/dynatrace-plain"]),
    ("Microsoft", "Microsoft", True, ["lobehub/microsoft-color"]),
    ("Neo4j", "Neo4j", True, ["simple-icons/neo4j"]),
    ("NVIDIA", "NVIDIA", True, ["simple-icons/nvidia"]),
    ("Red Hat", "Red Hat", True, ["simple-icons/redhat", "devicon/redhat/redhat-original", "devicon/redhat/redhat-plain"]),
    ("Ansible", "Red Hat", False, ["simple-icons/ansible"]),
    ("Azure", "Microsoft", False, ["lobehub/azure-color"]),
    ("Claude", "Anthropic", False, ["simple-icons/claude"]),
    ("Jenkins", "CloudBees", False, ["simple-icons/jenkins", "devicon/jenkins/jenkins-original"]),
    ("Kubernetes", "Cloud Native Computing Foundation", False, ["simple-icons/kubernetes"]),
]
NEEDS_COLOUR = {"lobehub/microsoft-color"}  # without the four colours, four squares could be any table

SIZE, EDGE = 96, 8            # logos are compared at 96x96 with a border of 8
SMALL = 32                    # and first sorted at 32x32
LONG_SIDE = 1600              # larger pages are scaled down to this
TILTS = range(-12, 13, 4)     # degrees
COARSE = 0.55                 # least likeness in the first sorting
THRESHOLD = 0.8               # least likeness to be reported. Measured: the best lookalike reached 0.75, and 19 in 20 test logos pass 0.86
COLOUR = 0.8
PRODUCT_WEIGHT = 0.8          # a product logo is weaker evidence of who issued the certificate


def fetch():
    """Downloads the packages, checks them, and keeps only the logos above as PNG files."""
    import requests, resvg_py
    CACHE.mkdir(parents=True, exist_ok=True)
    wanted = [f for *_, files in LOGOS for f in files]
    for package, (url, checksum) in PACKAGES.items():
        files = [f for f in wanted if f.startswith(package + "/")]
        if all(_png(f).exists() for f in files):
            continue
        data = requests.get(url, timeout=120).content
        if base64.b64encode(hashlib.sha512(data).digest()).decode() != checksum:
            raise ValueError(f"{url} is not the file that was expected.")
        with tarfile.open(fileobj=io.BytesIO(data)) as tar:
            for f in files:
                svg = tar.extractfile(f"package/icons/{f.split('/', 1)[1]}.svg").read().decode()
                _png(f).write_bytes(bytes(resvg_py.svg_to_bytes(svg_string=svg, width=400)))


def _png(file):
    return CACHE / (file.replace("/", "-") + ".png")


def _lab(rgb):
    return cv2.cvtColor(rgb.astype(np.float32) / 255, cv2.COLOR_RGB2LAB)


def _difference(lab, background):
    """0 where a point looks like the background, 1 where it differs the most."""
    d = np.linalg.norm(lab - background, axis=2)
    return np.clip(d / max(np.percentile(d, 95), 12), 0, 1)


def _match(a, b):
    a, b = a - a.mean(), b - b.mean()
    return float((a * b).sum() / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-6))


def _fit(box, size=SIZE, edge=EDGE):
    """The transform from the comparison square to a box."""
    x, y, w, h = box
    s = size - 2 * edge
    return np.float32([[w / s, 0, x - edge * w / s], [0, h / s, y - edge * h / s]])


def _cut(image, box, size=SIZE, edge=EDGE):
    """A box from the page, stretched to the comparison square."""
    x, y, w, h = box
    pad = [round(v * edge / (size - 2 * edge)) for v in (w, h)]
    x0, y0, x1, y1 = x - pad[0], y - pad[1], x + w + pad[0], y + h + pad[1]
    H, W = image.shape[:2]
    part = image[max(y0, 0):y1, max(x0, 0):x1]
    part = cv2.copyMakeBorder(part, max(-y0, 0), max(y1 - H, 0), max(-x0, 0), max(x1 - W, 0), cv2.BORDER_REPLICATE)
    return cv2.resize(part, (size, size), interpolation=cv2.INTER_AREA if w > size else cv2.INTER_LINEAR)


@functools.lru_cache(1)
def check():
    """Stops early, with the command to run, when the reference logos were never downloaded."""
    _library()


def _library():
    """Every reference logo as a difference map, and small tilted copies for the first sorting."""
    references, small = [], []
    for seen, provider, own, files in LOGOS:
        for file in files:
            if not _png(file).exists():
                raise FileNotFoundError("The reference logos are missing. Run once: python -m reader.logo")
            rgba = np.array(Image.open(_png(file)).convert("RGBA")).astype(np.float32)
            alpha = rgba[:, :, 3:] / 255
            x, y, w, h = cv2.boundingRect((alpha[:, :, 0] > 0.5).astype(np.uint8))
            rgba, alpha = rgba[y:y + h, x:x + w], alpha[y:y + h, x:x + w]
            maps = []
            for paper in ((255, 255, 255), (20, 35, 58)):  # several colours look different on white and on dark
                lab = _lab(rgba[:, :, :3] * alpha + np.float32(paper) * (1 - alpha))
                m = _difference(lab, _lab(np.uint8([[paper]]))[0, 0])
                if paper[0] < 255 and (m[alpha[:, :, 0] > 0.9] < 0.25).mean() > 0.02:  # nobody prints black parts on dark
                    continue
                if any(_match(m, other) > 0.98 for other, _ in maps):
                    continue
                maps.append((m, lab))
            for m, lab in maps:
                big = cv2.copyMakeBorder(m, h, h, w, w, cv2.BORDER_CONSTANT)
                square = _cut(big, (w, h, w, h))
                references.append(dict(file=file, seen=seen, provider=provider, own=own, map=square, inside=_inside(square), shape=w / h, colours=_cut(lab, (0, 0, w, h))[:, :, 1:]))
                for tilt in TILTS:
                    turn = cv2.getRotationMatrix2D((w * 1.5, h * 1.5), tilt, 1)
                    turned = cv2.warpAffine(big, turn, (3 * w, 3 * h))
                    box = cv2.boundingRect((turned > 0.3).astype(np.uint8))
                    v = _cut(turned, box, SMALL, 2).ravel()
                    # From the reference's square to this tilted copy's square.
                    start = _join(_inverse(_fit(box)), _join(turn, _fit((w, h, w, h))))
                    small.append((len(references) - 1, box[2] / box[3], (v - v.mean()) / np.linalg.norm(v - v.mean()), start))
    return references, small


def _inside(square):
    """The area within the outline of a logo. A plain circle has the outline of many logos but nothing inside."""
    hull = cv2.convexHull(np.argwhere(square > 0.5)[:, ::-1].astype(np.int32))
    area = cv2.fillConvexPoly(np.zeros((SIZE, SIZE), np.uint8), hull, 1)
    return cv2.erode(area, np.ones((7, 7))) > 0


def _join(a, b):
    """The transform that does b, then a."""
    return (np.vstack([a, [0, 0, 1]]) @ np.vstack([b, [0, 0, 1]]))[:2].astype(np.float32)


def _inverse(a):
    return cv2.invertAffineTransform(np.float32(a))


def _marks(lab):
    """Boxes around everything on the page that could be a logo."""
    H, W = lab.shape[:2]
    soft = cv2.GaussianBlur(lab, (0, 0), 1)
    change = cv2.morphologyEx(soft, cv2.MORPH_GRADIENT, np.ones((3, 3))).max(axis=2)
    boxes = set()
    # Parts of one logo can be apart, so gaps are closed in steps. The strict edges keep a logo apart from text close to it.
    for strength, gap in ((9, 1), (9, 3), (9, 5), (9, 9), (9, 15), (25, 1), (25, 3), (25, 5)):
        edges = (change > strength).astype(np.uint8)
        joined = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, np.ones((gap, gap)))
        for x, y, w, h, _ in cv2.connectedComponentsWithStats(joined)[2][1:]:
            x, y, w, h = x + 1, y + 1, w - 2, h - 2  # the edge is drawn just outside the shape
            if min(w, h) >= 18 and max(w, h) <= 0.6 * max(H, W) and 0.4 < w / h < 4:
                boxes.add((int(x), int(y), int(w), int(h)))
    return sorted(boxes)


def _candidates(image):
    """Every mark on the page with the reference it resembles most. find() keeps the good ones."""
    references, small = _library()
    rgb = np.array(image.convert("RGB"))
    scale = min(1, LONG_SIDE / max(rgb.shape[:2]))
    if scale < 1:
        rgb = cv2.resize(rgb, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    lab = _lab(rgb)
    boxes = _marks(lab)
    if not boxes:
        return []
    bank, shapes = np.array([s[2] for s in small]), np.array([s[1] for s in small])
    cuts, vectors = [], []
    for box in boxes:
        cut = _cut(lab, box)
        ring = np.concatenate([cut[:3].reshape(-1, 3), cut[-3:].reshape(-1, 3), cut[:, :3].reshape(-1, 3), cut[:, -3:].reshape(-1, 3)])
        d = _difference(cut, np.median(ring, axis=0))
        cuts.append((cut, d))
        v = _cut(d, (EDGE, EDGE, SIZE - 2 * EDGE, SIZE - 2 * EDGE), SMALL, 2).ravel()
        vectors.append((v - v.mean()) / (np.linalg.norm(v - v.mean()) + 1e-6))
    likeness = np.array(vectors) @ bank.T
    likeness[np.abs(np.log(np.array([w / h for _, _, w, h in boxes])[:, None] / shapes)) > 0.35] = 0
    out = []
    for (cut, d), box, row in zip(cuts, boxes, likeness):
        tried, best = set(), None
        for k in np.argsort(-row)[:40]:
            n = small[k][0]
            if row[k] < COARSE or len(tried) == 4:
                break
            if n in tried:
                continue
            tried.add(n)
            match = _line_up(references[n], small[k][3], cut, d, box)
            if match > (best["match"] if best else 0):
                best = dict(match=match, box=[round(v / scale) for v in box], **{f: references[n][f] for f in ("seen", "provider", "own")})
        if best:
            out.append(best)
    return sorted(out, key=lambda c: -c["match"])


def _line_up(ref, start, cut, d, box):
    """Shifts, turns and stretches the mark until it fits the reference. Returns how alike they are, from 0 to 1."""
    blur = max(1.0, 0.5 * SIZE / min(box[2:]))  # a small logo has less detail than the reference
    want = cv2.GaussianBlur(ref["map"], (0, 0), blur)
    got = cv2.GaussianBlur(d, (0, 0), 1).astype(np.float32)
    try:
        _, warp = cv2.findTransformECC(want, got, start.copy(), cv2.MOTION_AFFINE, (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 40, 1e-4), None, 1)
    except cv2.error:  # the two could not be lined up
        return 0
    # It must fill the box it was found in.
    corners = np.float32([[EDGE, EDGE, 1], [SIZE - EDGE, EDGE, 1], [SIZE - EDGE, SIZE - EDGE, 1], [EDGE, SIZE - EDGE, 1]])
    if np.abs(corners @ warp.T - corners[:, :2]).max() > 0.3 * (SIZE - 2 * EDGE):
        return 0
    # The logo as it lies on the page must still have roughly its own proportions and be roughly upright.
    a = _join(_fit(box), warp)[:, :2] @ np.diag([1, ref["shape"]])
    across, down = np.linalg.norm(a[:, 0]), np.linalg.norm(a[:, 1])
    if not (0.7 < across / down < 1.43 and abs(a[:, 0] @ a[:, 1]) < 0.3 * across * down and a[0, 0] > 0.9 * across and a[1, 1] > 0):
        return 0
    fitted = cv2.warpAffine(got, warp, (SIZE, SIZE), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)
    ink = ref["map"] > 0.5
    a, b = cv2.warpAffine(cut[:, :, 1:], warp, (SIZE, SIZE), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)[ink], ref["colours"][ink]
    colour = float((a * b).sum() / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-6))
    if ref["file"] in NEEDS_COLOUR and colour < COLOUR:
        return 0
    # Two things must hold: the pattern inside the outline agrees, and no single spot is very different.
    best = 0
    for extra in (0, 1.5, 3):  # the page may be out of focus, so the reference is also tried softer
        want = cv2.GaussianBlur(ref["map"], (0, 0), max(blur, min(blur + extra, 3.5)))
        inside = max(0, _match(want[ref["inside"]], fitted[ref["inside"]]))
        gain = np.clip(np.linalg.norm(want) / (np.linalg.norm(fitted) + 1e-6), 0.7, 1.4)  # thin lines get paler when blurred
        worst = float(cv2.GaussianBlur(np.abs(want - gain * fitted), (0, 0), 5)[EDGE:-EDGE, EDGE:-EDGE].max())
        best = max(best, inside * (1 - worst))
    return best


def find(image, lines=None):
    """Logos on an upright page, best first. Empty when unsure.

    `provider` is who the logo implies, `seen` is the logo itself. When `own` is False it is a product
    logo (Jenkins, not CloudBees): a hint about the provider, so its score is lowered.
    `lines` is the text OCR found. It isn't needed so far.
    """
    out = []
    for c in _candidates(image):
        if c["match"] < THRESHOLD or any(_overlap(c["box"], o["box"]) > 0.3 for o in out):
            continue
        how = f"{c['seen']} logo" if c["own"] else f"{c['seen']} product logo, which implies {c['provider']}"
        out.append(dict(provider=c["provider"], score=round(c["match"] * (1 if c["own"] else PRODUCT_WEIGHT), 3), box=c["box"], how=how, seen=c["seen"], own=c["own"]))
    return sorted(out, key=lambda o: -o["score"])


def _overlap(a, b):
    """How much of the smaller box is shared."""
    w = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
    h = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
    return max(w, 0) * max(h, 0) / min(a[2] * a[3], b[2] * b[3])


if __name__ == "__main__":
    fetch()
    print(f"{len(list(CACHE.glob('*.png')))} reference logos in {CACHE}")
