"""Builds the logo test set: samples-logo/L01..L20 and answers-logo.json.

Like make_blind.py, this was written without looking at the reader or its results.
Here the provider is often shown only by its logo. Logos come from three npm packages,
fetched at pinned versions into .cache/; they are trademarks of their owners. Page
designs are our own and copy no provider's certificate. Every person, ID and signatory
is invented, and every page has a red SPECIMEN box.
Run: python make_logos.py
"""
import base64, hashlib, io, json, math, os, random, re, tarfile, urllib.request
from pathlib import Path

import cv2
import numpy as np
from playwright.sync_api import sync_playwright

HERE = Path(__file__).parent
OUT = HERE / "samples-logo"
CACHE = HERE / ".cache"
CHROMIUM = os.environ.get("CHROMIUM", "/opt/pw-browsers/chromium")

DYN, WOR, CLB, RH, NV, ANT = "Dynatrace", "Workato", "CloudBees", "Red Hat", "NVIDIA", "Anthropic"
CJE = "Certified Jenkins Engineer"
RHS = "Red Hat Certified Specialist in Developing Automation with Ansible Automation Platform"
RHCE = "Red Hat Certified Engineer"
AIIO = "NVIDIA-Certified Associate: AI Infrastructure and Operations"
GENL = "NVIDIA-Certified Associate: Generative AI LLMs"
AII = "NVIDIA-Certified Professional: AI Infrastructure"
CCA = "Claude Certified Architect – Foundations"

# ---------- logos
PACKAGES = {  # name: (tarball, sha512 published by npm)
    "simple-icons": ("https://registry.npmjs.org/simple-icons/-/simple-icons-16.41.0.tgz",
                     "29nOUWjDlGmcPn2IOPbYRsvDDPnQgtI3WHv2Fm/BD4eVe8rtdf+h07v4rAEco0B/jx9H3vsFjPbKZzrbzs/xbQ=="),
    "devicon": ("https://registry.npmjs.org/devicon/-/devicon-2.18.0.tgz",
                "jmLZPdTfO9d0GlnTX8Qw2SxZj71My6WAVEZtgmWErVju/uSUqmk2hxKzXo9Pw7IfqV9PEwcOKrywZA1etryRPA=="),
    "lobehub": ("https://registry.npmjs.org/@lobehub/icons-static-svg/-/icons-static-svg-1.107.0.tgz",
                "eCcev8PGmtOMm67S/bzLHM/XH9XOMbdv5PW8h2gfpT7O81DbD+dz+91+I5P9YPS1HdLXViXFsHZH/jUBBvJNcA=="),
}
LOGOS = {  # key: (package, file, viewBox that trims the empty border, or None)
    "cloudbees": ("simple-icons", "cloudbees.svg", None),
    "jenkins": ("devicon", "jenkins/jenkins-original.svg", None),
    "ansible": ("devicon", "ansible/ansible-original.svg", None),
    "redhat-word": ("devicon", "redhat/redhat-original-wordmark.svg", None),
    "dynatrace-word": ("devicon", "dynatrace/dynatrace-original-wordmark.svg", "0 51 128 26"),
    "dynatrace": ("devicon", "dynatrace/dynatrace-original.svg", None),
    "nvidia-word": ("lobehub", "nvidia-text.svg", None),
    "nvidia": ("lobehub", "nvidia-color.svg", "0 3.6 24 16.8"),
    "anthropic-word": ("lobehub", "anthropic-text.svg", None),
    "anthropic": ("lobehub", "anthropic.svg", "0 3 24 18"),
    "claude": ("lobehub", "claude-color.svg", None),
    "docker": ("devicon", "docker/docker-original.svg", None),
    "kubernetes": ("devicon", "kubernetes/kubernetes-original.svg", None),
    "terraform": ("devicon", "terraform/terraform-original.svg", None),
    "python": ("devicon", "python/python-original.svg", None),
    "grafana": ("devicon", "grafana/grafana-original.svg", None),
}

def fetch_logos():
    """Download each package once, check it, and keep only the SVGs used here."""
    for package, (url, sha) in PACKAGES.items():
        folder = CACHE / url.rsplit("/", 1)[1].removesuffix(".tgz")
        wanted = {f: folder / f.replace("/", "-") for p, f, _ in LOGOS.values() if p == package}
        if not all(t.exists() for t in wanted.values()):
            data = urllib.request.urlopen(url, timeout=60).read()
            if base64.b64encode(hashlib.sha512(data).digest()).decode() != sha: raise SystemExit(f"{package}: download does not match the pinned version")
            folder.mkdir(parents=True, exist_ok=True)
            with tarfile.open(fileobj=io.BytesIO(data)) as tar:
                for f, target in wanted.items(): target.write_bytes(tar.extractfile(f"package/icons/{f}").read())
        for key, (p, f, box) in LOGOS.items():
            if p == package: SVG[key] = (wanted[f].read_text(), box)
SVG = {}

def logo(key, height, colour="#111", style=""):
    """The logo as a picture, so its name never ends up as text in a PDF."""
    svg, box = SVG[key]
    svg = svg.replace("currentColor", colour)
    if box: svg = re.sub(r'viewBox="[^"]*"', f'viewBox="{box}"', svg, count=1)
    head = svg[:svg.index(">", svg.index("<svg"))]
    if LOGOS[key][0] == "simple-icons": svg = svg.replace("<svg", f'<svg fill="{colour}"', 1)
    w, h = map(float, re.search(r'viewBox="[-\d.]+[ ,]+[-\d.]+[ ,]+([\d.]+)[ ,]+([\d.]+)"', head).groups())
    svg = re.sub(r'(<svg[^>]*?)\s(?:width|height)="[^"]*"', r"\1", svg, count=2)
    return (f'<img style="width:{height * w / h:.1f}px;height:{height}px;{style}" '
            f'src="data:image/svg+xml;base64,{base64.b64encode(svg.encode()).decode()}">')

# ---------- shared page parts
BASE = """*{box-sizing:border-box;margin:0}body{color:#1d1d1f}img{display:block}
.pg{position:relative;overflow:hidden;background:#fff}
.spec{position:absolute;left:0;right:0;bottom:8px;text-align:center;font:10.5px 'Liberation Sans';color:#666;white-space:nowrap}
.stamp{position:absolute;display:flex;align-items:center;justify-content:center;background:#d3121b;color:#fff;font-family:'Liberation Sans';font-weight:700;letter-spacing:1px}"""

def line(provider, style=""):
    return f'<div class="spec" style="{style}">TEST SPECIMEN with an invented person. Not a real certificate and not issued by {provider}.</div>'

def stamp(size, where, shape=3.4, share=.034):
    """Red SPECIMEN box covering `share` of the page. `shape` is its width divided by its height."""
    h = math.sqrt(size[0] * size[1] * share / shape); w = h * shape
    return f'<div class="stamp" style="width:{w:.0f}px;height:{h:.0f}px;font-size:{min(w / 6.9, h * .7):.0f}px;{where}">SPECIMEN</div>'

def ink(seed, width=170, colour="#1c2f6b"):
    """A scribbled signature that spells nothing."""
    r = random.Random(seed); x, y = 8, 34; d = f"M{x} {y}"
    for i in range(r.randint(6, 9)):
        nx = x + r.uniform(11, 22); up = r.uniform(4, 26) if i % 3 else 2
        d += f"C{x + r.uniform(2, 14):.0f} {up:.0f} {nx + r.uniform(-14, 4):.0f} {up:.0f} {nx:.0f} {r.uniform(28, 42):.0f}"; x = nx
    d += f"Q{x + 12:.0f} 52 {x - 60:.0f} 47"
    return f'<svg width="{width}" height="{width * .3:.0f}" viewBox="0 0 185 56" style="display:block"><path d="{d}" fill="none" stroke="{colour}" stroke-width="2.1" stroke-linecap="round"/></svg>'

def item(cert, prov, issued=None, expires=None, cid=None):
    return dict(certification=cert, provider=prov, issued=issued, expires=expires, credential_id=cid)

CASES = []
def case(size, css, body, kind, level, shown, trick, outcome, name=None, items=(), flags=(), fx=None, scale=1.5):
    CASES.append(dict(id=f"L{len(CASES)+1:02d}", size=size, css=css, body=body, kind=kind, level=level, trick=trick, outcome=outcome,
                      name=name, items=list(items), flags=list(flags), provider_shown=shown, fx=fx, scale=scale))

A4L, A4P, LTR = (1123, 794), (794, 1123), (816, 1056)

def build():
    # ---------- certificates that should be read
    # L01
    case(A4L, """.pg{font-family:Inter;display:grid;grid-template-columns:270px 1fr}.l{background:#eaf4f7;padding:56px 0;display:flex;flex-direction:column;align-items:center}
.r{padding:92px 80px}.k{font-size:17px;color:#4b6470}h1{font-size:50px;letter-spacing:-1px;margin:8px 0 30px}.c{font-size:30px;color:#0f6a80;font-weight:600;margin:6px 0 22px}.t{font-size:16px;line-height:1.6;max-width:600px;color:#333}
.g{display:grid;grid-template-columns:repeat(3,1fr);margin-top:56px;border-top:2px solid #1997b5;padding-top:16px;font-size:19px;font-weight:600}.g small{display:block;font-weight:400;font-size:13px;color:#5b6d75;margin-top:4px}.s{margin-top:44px;font-size:13px;color:#444}""",
         f"""<div class="pg"><div class="l">{logo("cloudbees", 150, "#1997b5")}</div><div class="r"><div class="k">This credential belongs to</div><h1>Nur Izzati Roslan</h1>
<div class="k">who is now a</div><div class="c">{CJE}</div><p class="t">The holder sat a supervised exam on pipelines, agents, shared libraries and controller upkeep, and met the pass mark in every section.</p>
<div class="g"><div>14 January 2026<small>First day of validity</small></div><div>13 January 2029<small>Last day of validity</small></div><div>JE-6620-418<small>Holder reference</small></div></div>
<div class="s">{ink(3)}Margit Oldenkamp, Exam Programme Lead</div></div>{stamp(A4L, "left:20px;bottom:52px", 1.75)}{line(CLB)}</div>""",
         "pdf", "hard", "symbol logo", "Only the CloudBees symbol shows the provider; values sit above their labels; it expires the day before the anniversary", "read",
         "Nur Izzati Roslan", [item(CJE, CLB, "2026-01-14", "2029-01-13", "JE-6620-418")])

    # L02
    sheet = (1010, 700)
    case((1400, 880), """.pg{font-family:Carlito;background:#51565c}.tb{height:48px;background:#2f3337;color:#dfe3e6;display:flex;align-items:center;gap:30px;padding:0 22px;font-size:15px}.tb b{font-weight:400;margin-right:auto}
.sd{position:absolute;left:0;top:48px;bottom:0;width:190px;background:#3c4146;padding:26px 30px;color:#c9ced2;font-size:13px;text-align:center}.th{width:130px;height:90px;background:#fff;border:3px solid #6ea8dc;margin-bottom:8px;padding:12px}.th i{display:block;height:5px;background:#d9dcdf;margin-bottom:8px}
.sh{position:absolute;left:290px;top:90px;width:1010px;height:700px;background:#fffdf8;font-family:Caladea;padding:52px 70px}.a{display:flex;align-items:center;height:104px}
.n{font-size:40px;margin:54px 0 12px}.p{font-size:20px;line-height:1.55}.q{font-size:32px;color:#b2532f;margin:10px 0 44px}.z{display:flex;gap:70px;font-size:17px}.z b{display:block;font-size:14px;color:#7c6f66;font-weight:400;margin-bottom:4px}""",
         f"""<div class="pg"><div class="tb"><b>IMG_export_0021.pdf</b><span>1 / 1</span><span>90%</span><span>Print</span><span>Download</span></div><div class="sd"><div class="th"><i></i><i></i><i></i><i></i></div>1</div>
<div class="sh"><div class="a">{logo("claude", 104)}</div><p class="n">Arvind s/o Muthusamy</p><p class="p">passed the proctored examination and may use the title</p><p class="q">{CCA}</p>
<div class="z"><span><b>Date passed</b>Sep 21, 2026</span><span><b>Validity</b>12 months from the date passed</span><span><b>Certificate ref.</b>CCAF-26-118904</span></div>
<div style="margin-top:34px;font-size:14px">{ink(8, 150)}Odile Brackwater, Assessment Lead</div>{stamp((1400, 880), "right:0;top:0")}{line(ANT)}</div></div>""",
         "png", "hard", "product logo only", "Screenshot of a PDF viewer; only the Claude logo is shown, never the provider; expiry is given only as 12 months", "read",
         "Arvind s/o Muthusamy", [item(CCA, ANT, "2026-09-21", "2027-09-21", "CCAF-26-118904")])

    # L03
    case(A4P, """.pg{font-family:Carlito;padding:60px 70px}.top{display:flex;align-items:flex-end;gap:26px;border-bottom:5px solid #335061;padding-bottom:20px}.top h1{font-size:40px;line-height:1.1;color:#335061}
.p{font-size:20px;margin-top:46px}.n{font-size:44px;font-weight:700;margin:6px 0 30px}.d{font-size:19px;line-height:1.55}.w{margin-top:44px;font-size:21px}.w div{display:flex;justify-content:space-between;border-bottom:1px solid #b9c3c9;padding:12px 0}.w b{font-weight:700}.sg{display:flex;gap:80px;margin-top:50px;font-size:15px}""",
         f"""<div class="pg"><div class="top">{logo("jenkins", 190)}<h1>Certified<br>Jenkins<br>Engineer</h1></div><p class="p">Presented to</p><p class="n">Hew Mei Fong</p>
<p class="d">for showing, under exam conditions, that she can plan, secure and run a Jenkins installation used by several teams at once.</p>
<div class="w"><div><b>09/30/2025</b><span>certified on</span></div><div><b>09/30/2028</b><span>certified to</span></div><div><b>C7Q-0094-1185</b><span>credential number</span></div></div>
<div class="sg"><div>{ink(21)}Lennart Voskuil<br>Chief Examiner</div><div>{ink(34)}Bronagh Teasdale<br>Records Officer</div></div>{stamp(A4P, "right:40px;bottom:46px")}{line(CLB)}</div>""",
         "jpg", "hard", "product logo only", "Phone photo; the only logo is Jenkins, and CloudBees is never named; month-first dates that can only be read one way; labels come after the values", "read",
         "Hew Mei Fong", [item(CJE, CLB, "2025-09-30", "2028-09-30", "C7Q-0094-1185")], fx="handheld")

    # L04
    case(LTR, """.pg{font-family:'Liberation Sans';display:grid;grid-template-columns:1fr 250px}.m{padding:70px 46px 0 60px}.m h2{font-size:15px;letter-spacing:4px;font-weight:400;color:#666;margin:46px 0 60px}.n{font-size:35px;font-weight:700;line-height:1.2}.x{font-size:17px;margin:20px 0;color:#444}.c{font-size:27px;line-height:1.35}
.f{margin-top:70px;font-size:14px}.b{background:#f0f0f0;padding:290px 26px 0;font-size:18px;line-height:1.35}.b p{margin-bottom:34px}.b small{display:block;font-size:12.5px;color:#666;margin-bottom:5px}""",
         f"""<div class="pg"><div class="m">{logo("ansible", 120)}<h2>CONFIRMATION OF SPECIALIST STATUS</h2><p class="n">Siti Hajar Md. Noor</p><p class="x">has satisfied the requirements for</p><p class="c">{RHS}</p>
<div class="f">{ink(55, 190)}Caspian Rothwell<br>Director of Skills Testing</div></div>
<div class="b"><p><small>Achieved</small>2025-05-16</p><p><small>Remains current until</small>2028-05-16</p><p><small>Certification number</small>318-442-905</p><p><small>Delivered at</small>Testing room 4, Shah Alam</p><p><small>Language</small>English</p></div>
{stamp(LTR, "right:0;top:60px", 2.7)}{line(RH)}</div>""",
         "pdf", "plain", "product logo only", "Only the Ansible logo is shown, and Red Hat appears just inside the long certification name; details are in a side column", "read",
         "Siti Hajar Md. Noor", [item(RHS, RH, "2025-05-16", "2028-05-16", "318-442-905")])

    # L05
    case(A4L, """.pg{font-family:Caladea;padding:52px 76px}.hd{display:flex;gap:40px;align-items:center}.hd h1{font-size:25px;font-weight:400;color:#555}.bd{display:grid;grid-template-columns:200px 1fr;row-gap:24px;margin-top:50px;font-size:19px;align-items:baseline}.bd span{color:#777;font-size:16px}.bd b{font-size:33px}
.ft{display:flex;justify-content:space-between;margin-top:62px;font-size:14.5px;align-items:flex-end}.ft p{text-align:right;line-height:1.7;color:#666}""",
         f"""<div class="pg"><div class="hd">{logo("redhat-word", 150)}<h1>Certification record</h1></div>
<div class="bd"><span>Name</span><b>Loh Wen Xuan, Patrick</b><span>Holds the title</span><b>{RHCE}</b><span>Earned</span><div>4 Nov 2025</div><span>Current through</span><div>4 Nov 2028</div><span>Record no.</span><div>407-118-263</div></div>
<div class="ft"><div>{ink(77)}Philippa Dunmore-Achebe, Certification Services</div><p>Copy printed on 12 Dec 2025<br>Copies older than 90 days should be checked again</p></div>{stamp(A4L, "right:50px;top:50px")}{line(RH)}</div>""",
         "pdf", "plain", "wordmark logo", "The provider is a wordmark drawn as a picture, so it isn’t in the PDF text; a print date sits near the real dates; name ends with an English name after a comma", "read",
         "Loh Wen Xuan, Patrick", [item(RHCE, RH, "2025-11-04", "2028-11-04", "407-118-263")])

    # L06
    case(A4L, """.pg{font-family:FreeSans;padding:56px 70px;background:linear-gradient(#fff 77%,#eef0fb 77%)}.t{font-size:64px;font-weight:700;letter-spacing:-1px;margin:64px 0 4px}.s{font-size:20px;color:#555}.n{font-size:35px;margin:54px 0 6px}.u{font-size:17px;color:#444}
.b{position:absolute;left:70px;right:70px;top:640px;display:flex;gap:64px;font-size:18px}.b span{white-space:nowrap}.b em{font-style:normal;color:#6a5fa8}""",
         f"""<div class="pg">{logo("dynatrace-word", 62)}<div class="t">Dynatrace Associate</div><div class="s">Certificate of proficiency</div>
<div class="n">AHMAD ZULHILMI B. KAMARUDDIN</div><div class="u">showed sound working knowledge of monitoring, dashboards and problem analysis.</div>
<div class="b"><span><em>Awarded</em> 23.06.2026</span><span><em>Ends</em> 23.06.2028</span><span><em>ID</em> DA-44710926</span><span><em>Assessed by</em> Severin Halloway</span></div>{stamp(A4L, "right:50px;top:50px")}{line(DYN)}</div>""",
         "jpg", "plain", "wordmark logo", "Colour office scan; the certification is printed far larger than the name; dates with dots; name in capitals with “B.”; an assessor is named beside the ID", "read",
         "AHMAD ZULHILMI B. KAMARUDDIN", [item("Dynatrace Associate", DYN, "2026-06-23", "2028-06-23", "DA-44710926")], fx="flatbed")

    # L07
    case(A4L, """.pg{font-family:'Liberation Serif';text-align:center;padding:50px 120px}.o{font-size:18px;color:#555;margin-top:26px}.n{font-size:46px;font-style:italic;margin:12px 0 22px}.c{font-size:36px;font-weight:700;margin:12px 0}.w{font-size:19px;margin-top:22px}
.sg{display:grid;grid-template-columns:repeat(3,1fr);margin-top:44px;font-size:14px;justify-items:center}.v{position:absolute;right:34px;top:140px;writing-mode:vertical-rl;font:15px 'Liberation Mono';color:#555}""",
         f"""<div class="pg">{logo("dynatrace", 120, style="margin:auto")}<div class="o">In recognition of advanced practice, the title of</div><div class="c">Dynatrace Professional</div><div class="o" style="margin-top:14px">is conferred on</div><div class="n">Renée Tan Li Ann</div>
<div class="w">Conferred on Monday, 17 August 2026</div><div class="sg"><div>{ink(91, 150)}Anselm Verhoeven<br>Panel chair</div><div>{ink(92, 150)}Ottilie Marsh<br>Panel member</div><div>{ink(93, 150)}Joaquin Bellweather<br>Panel member</div></div>
<div class="v">Certificate No. P-2026-5518</div>{stamp(A4L, "left:36px;top:36px", 3.0)}{line(DYN)}</div>""",
         "pdf", "hard", "symbol logo", "Only the cube symbol is shown as the issuer; no expiry anywhere; the ID runs up the side of the page; three signatories; accented name", "read",
         "Renée Tan Li Ann", [item("Dynatrace Professional", DYN, "2026-08-17", None, "P-2026-5518")], ["confirm_expiry"])

    # L08
    case(A4P, """.pg{font-family:Carlito;padding:64px 60px;font-size:18px;line-height:1.55}.to{margin:52px 0 30px}h1{font-size:27px;margin-bottom:20px}table{width:100%;border-collapse:collapse;margin:34px 0;font-size:16px;line-height:1.35}th{background:#1f1f1f;color:#fff;font-weight:400;text-align:left;padding:10px}td{border:1px solid #bbb;padding:14px 10px;vertical-align:top}""",
         f"""<div class="pg">{logo("nvidia-word", 44)}<div class="to">Reference: candidate file 20931<br>Kuala Lumpur, 10 March 2026</div><h1>Statement of certification</h1><p>We confirm that <b>Mohd Firdaus Hakimi bin Johari</b> has been certified as shown below. The certification is personal and cannot be passed to another person or to an employer.</p>
<table><tr><th style="width:39%">Certification</th><th>Awarded</th><th>Renewal due</th><th>Number</th></tr><tr><td>{AIIO}</td><td style="white-space:nowrap">3-Mar-2026</td><td style="white-space:nowrap">3-Mar-2028</td><td>NCA-AIIO-0073316</td></tr></table>
<p>Exam score: 83 out of 100. Pass mark: 70.</p><p style="margin-top:18px">Please quote the certification number, and not the candidate file, in any request to check this statement.</p>
<div style="margin-top:50px;font-size:16px">{ink(120)}Thaddeus Quillfeather<br>Candidate Records</div>{stamp(A4P, "right:44px;bottom:60px")}{line(NV)}</div>""",
         "pdf", "hard", "wordmark logo", "Letter with a small table; the letter date and a candidate file number are printed too and must not be used", "read",
         "Mohd Firdaus Hakimi bin Johari", [item(AIIO, NV, "2026-03-03", "2028-03-03", "NCA-AIIO-0073316")])

    # L09
    case(LTR, """.pg{font-family:Inter;padding:54px 60px;background:#fbfbf9}.e{display:flex;justify-content:center;margin-top:60px}.c{text-align:center;font-size:31px;font-weight:700;line-height:1.3;margin:36px 0 34px}.o{text-align:center;font-size:16px;color:#555}.n{text-align:center;font-size:40px;margin:10px 0 44px}
.q{display:grid;grid-template-columns:1fr 1fr;border:1.5px solid #76b900}.q div{padding:16px 22px;font-size:20px;border:.7px solid #cfe3a8}.q small{display:block;font-size:13px;color:#666;margin-bottom:4px}""",
         f"""<div class="pg"><div class="e" style="margin-top:86px">{logo("nvidia", 130)}</div><div class="c">NVIDIA-Certified Associate:<br>Generative AI LLMs</div><div class="o">Certificate holder</div><div class="n">Jagdeep Singh Gill</div>
<div class="q"><div><small>Issue date</small>July 9th, 2026</div><div><small>Expiry date</small>July 9th, 2028</div><div><small>Certificate ID</small>GL-7742-3B9V</div><div><small>Exam format</small>Remote, 60 minutes</div></div>
<div style="margin:34px auto 0;width:220px;text-align:center;font-size:14px">{ink(140, 200)}Wilhelmina Oster<br>Exam Integrity</div>{stamp(LTR, "right:36px;top:32px")}{line(NV)}</div>""",
         "jpg", "plain", "symbol logo", "Phone photo of a slightly curled page in cool light; dates written as “July 9th”; details in a two by two grid", "read",
         "Jagdeep Singh Gill", [item(GENL, NV, "2026-07-09", "2028-07-09", "GL-7742-3B9V")], fx="curled")

    # L10
    case(A4L, """.pg{font-family:Inter;background:#10151b;color:#eef2f5;padding:70px 80px}.i{font-size:17px;color:#9fb0bd}.n{font-size:52px;font-weight:700;margin:96px 0 12px}.c{font-size:27px;color:#a8d94a}.r{display:flex;gap:70px;margin-top:84px;font-size:19px}.r small{display:block;color:#9fb0bd;font-size:13.5px;margin-bottom:6px}.k{margin-top:52px;font-size:13.5px;color:#9fb0bd}""",
         f"""<div class="pg"><div class="i">Certification issued by NVIDIA</div><div class="n">Aishwarya Pillai</div><div class="c">{AII}</div>
<div class="r"><div><small>Awarded</small>March 2026</div><div><small>Valid until</small>31 March 2028</div><div><small>Credential</small>AIIP-26-0390-C</div><div><small>Track</small>Data centre</div></div>
<div class="k">Check this credential at verify.example.com/AIIP-26-0390-C</div>{stamp(A4L, "right:60px;top:54px")}{line(NV, "color:#9aa7b1")}</div>""",
         "pdf", "hard", "text", "Light text on a dark page, no logo; the award date is only a month and year, so there is no full issue date", "read",
         "Aishwarya Pillai", [item(AII, NV, None, "2028-03-31", "AIIP-26-0390-C")])

    # L11
    case(A4P, """.pg{font-family:FreeSans;padding:120px 80px}.y{font-size:22px;color:#0c6b62;font-weight:700}.n{font-size:41px;margin:80px 0 24px}.t{font-size:22px;line-height:1.6}.t b{font-size:30px}.d{display:flex;justify-content:space-between;margin-top:90px;border-top:1px solid #0c6b62;padding-top:18px;font-size:20px}.x{margin-top:90px;font-size:15px;line-height:1.6;color:#444}""",
         f"""<div class="pg"><div class="y">Workato</div><div class="n">Shereen Ooi</div><div class="t">has completed the learning path and passed the final assessment for<br><b>Automation Pro I</b></div>
<div class="d"><span>Completed 29 JAN 2026</span><span>Expires 29 JAN 2028</span></div><div class="x">{ink(171)}Evander Lindqvist-Moore<br>Learning Programmes</div>
<div class="x" style="margin-top:46px">Skills covered: connectors, triggers, data pills, simple conditions.<br>Page 1 of 1</div>{stamp(A4P, "right:50px;top:50px")}{line(WOR)}</div>""",
         "pdf", "plain", "text", "The wording talks about completing a learning path, but it is a certification; no ID is printed", "read",
         "Shereen Ooi", [item("Automation Pro I", WOR, "2026-01-29", "2028-01-29", None)])

    # L12
    chat = (430, 860)
    case(chat, """.pg{font-family:Inter;background:#e8e4dc}.st{display:flex;justify-content:space-between;padding:10px 20px 4px;font-size:13px;background:#28527a;color:#fff}.hd{background:#28527a;color:#fff;padding:10px 20px 14px;font-size:18px}.hd small{display:block;font-size:12px;opacity:.85}
.dy{text-align:center;font-size:12px;color:#666;margin:16px 0}.ms{background:#fff;border-radius:10px;padding:9px 12px;font-size:15px;margin:0 90px 10px 14px}.me{background:#d6ecc8;margin:0 14px 10px 120px}.ms small{display:block;text-align:right;color:#888;font-size:11px;margin-top:3px}
.cd{position:relative;margin:0 14px 10px;background:#fff;border:6px solid #fff;border-radius:10px}.in{position:relative;height:312px;background:#f5f8ff;border:2px solid #31489c;padding:14px 18px;font-family:Carlito}.in h3{font-size:15px;font-weight:400;color:#31489c;line-height:1.3}.in h2{font-size:27px;margin:44px 0 2px}.in p{font-size:14px;line-height:1.5}.in b{font-size:18px}.in .g{display:flex;justify-content:space-between;margin-top:22px;font-size:13.5px}.in .g i{display:block;font-style:normal;color:#66708f;font-size:11.5px}
.bar{position:absolute;left:14px;right:14px;bottom:16px;background:#fff;border-radius:20px;padding:11px 18px;font-size:14px;color:#999}""",
         f"""<div class="pg"><div class="st"><span>21:47</span><span>4G &nbsp;63%</span></div><div class="hd">Faridah (Ops team)<small>last seen today at 21:44</small></div><div class="dy">Yesterday</div>
<div class="ms">Did your result come out already?<small>21:40</small></div><div class="ms me">Yes, passed! Sending it now<small>21:42</small></div>
<div class="cd"><div class="in"><h3>Workato<br>Certification award</h3><h2>Daniel Iskandar Yusof</h2><p>is certified at the level of<br><b>Automation Pro II</b></p>
<div class="g"><span><i>Date of award</i>12 Oct 2026</span><span><i>Renew before</i>12 Oct 2028</span><span><i>Award ID</i>a7f3-20be-91cc</span></div>{stamp(chat, "right:0;top:0", 3.3)}{line(WOR, "font-size:7.3px;bottom:5px")}</div></div>
<div class="ms">Congrats Daniel! Upload it to the register before 1 Nov 2026 ya<small>21:46</small></div><div class="bar">Message</div></div>""",
         "png", "hard", "text", "Chat screenshot with the certificate as a small picture; another person’s name, clock times and an upload deadline surround it", "read",
         "Daniel Iskandar Yusof", [item("Automation Pro II", WOR, "2026-10-12", "2028-10-12", "a7f3-20be-91cc")], scale=3)

    # L13
    case(A4L, """.pg{font-family:Caladea;padding:46px}.fr{border:3px double #8a5a2b;height:668px;display:grid;grid-template-columns:1fr 1fr}.a{padding:60px 46px;border-right:1px solid #d8c6b0}.a h1{font-size:42px;color:#8a5a2b;line-height:1.15}.a p{font-size:18px;line-height:1.6;margin-top:26px}
.b{padding:190px 46px 0;font-size:20px}.b div{margin-bottom:26px}.b small{display:block;color:#8a7a68;font-size:14.5px;margin-bottom:3px}""",
         f"""<div class="pg"><div class="fr"><div class="a"><h1>Automation<br>Pro III</h1><p>The highest of three levels. Holders design, review and govern automation across a whole organisation.</p><p>Awarded by Workato on the advice of its assessors.</p><div style="margin-top:96px;font-size:15px">{ink(201, 190)}Rosamund Tilney-Okoro<br>Lead Assessor</div></div>
<div class="b"><div><small>Awarded to</small><b style="font-size:30px">Chandran Velu</b></div><div><small>Date awarded</small>07/08/2026</div><div><small>Date of expiry</small>07/08/2028</div><div><small>Serial</small>WKT/AP3/00519</div></div></div>{stamp(A4L, "right:78px;top:80px")}{line(WOR)}</div>""",
         "pdf", "hard", "text", "07/08/2026 could be 7 August or July 8, so it must be flagged; the certification and the holder are on opposite halves of the page", "read",
         "Chandran Velu", [item("Automation Pro III", WOR, None, None, "WKT/AP3/00519")], ["ambiguous_date"])

    # L14
    case(A4L, """.pg{font-family:'Liberation Serif';background:#faf6ee;padding:60px 90px}.c{font-size:39px;margin:58px 0 18px}.t{font-size:22px;line-height:1.6}.n{font-size:36px;font-weight:700;margin:12px 0 40px}.f{display:flex;justify-content:space-between;align-items:flex-end;margin-top:40px;font-size:18px;line-height:1.8}""",
         f"""<div class="pg">{logo("anthropic-word", 34)}<div class="c">{CCA}</div><div class="t">The person named here designs dependable systems with Claude and has proved it by examination.</div><div class="n" style="margin-top:36px">Syarifah Nadhirah binti Syed Omar</div>
<div class="f"><div>Granted: 1 December 2026<br>Lapses: 1 December 2027<br>Credential code: FND-8H2K-55TZ</div><div style="font-size:15px;line-height:1.4">{ink(230, 200)}Cornelius Adebayo-Finch<br>Head of Examinations</div></div>{stamp(A4L, "right:50px;top:44px")}{line(ANT)}</div>""",
         "jpg", "plain", "wordmark logo", "Scan of a page that was folded in half, saved small; expiry is called “Lapses”; long name with “binti”", "read",
         "Syarifah Nadhirah binti Syed Omar", [item(CCA, ANT, "2026-12-01", "2027-12-01", "FND-8H2K-55TZ")], fx="folded")

    # ---------- a person has to help
    # L15
    case(A4L, """.pg{font-family:'Liberation Sans';padding:60px 90px}.h{display:flex;align-items:center;height:130px}.t{font-size:56px;font-weight:700;margin:44px 0 6px}.s{font-size:20px;color:#555}.n{font-size:36px;margin:44px 0 40px}.g{display:flex;gap:90px;font-size:19px}.g small{display:block;font-size:14px;color:#666;margin-bottom:5px}""",
         f"""<div class="pg"><div class="h">{logo("nvidia", 130)}</div><div class="t">Certified Associate</div><div class="s">Associate level certification, awarded after examination</div><div class="n">Fong Kai Shen</div>
<div class="g"><div><small>Certified since</small>18 May 2026</div><div><small>Certified until</small>18 May 2028</div><div><small>Certificate no.</small>CA-0061274</div></div><div style="margin-top:44px;font-size:14px">{ink(260)}Isolde Farnham-Reyes, Certification Office</div>{stamp(A4L, "right:50px;top:50px")}{line(NV)}</div>""",
         "pdf", "hard", "symbol logo", "The title is only “Certified Associate” and the provider is only a symbol; that provider has several associate certifications, so the exact one can’t be known", "help",
         "Fong Kai Shen", [item("Certified Associate", NV, "2026-05-18", "2028-05-18", "CA-0061274")])

    # L16
    case(A4P, """.pg{font-family:Caladea;padding:80px 84px}.k{font-size:20px;line-height:1.7;margin-top:60px}.n{font-size:38px;margin:20px 0;color:#0d4b57}.c{font-size:31px;font-weight:700;margin:20px 0 50px}.r{font-size:18px;line-height:2}.r span{display:inline-block;width:210px;color:#667}""",
         f"""<div class="pg"><img src="{INVENTED}" style="width:430px"><div class="k">By decision of the examination committee,</div><div class="n">Muhd Haziq Ramli</div><div class="k" style="margin-top:0">is registered as a</div><div class="c">Certified Telemetry Steward</div>
<div class="r"><span>Registered on</span>6 February 2026<br><span>Registration ends</span>5 February 2029<br><span>Registration number</span>KTG-S-02216</div><div style="margin-top:60px;font-size:15px">{ink(290)}Datin Seraphina Goh<br>Committee Secretary</div>{stamp(A4P, "right:50px;bottom:60px")}{line("Kelisa Telemetry Guild")}</div>""",
         "pdf", "hard", "wordmark logo", "Complete certificate from an invented provider nobody has listed; its name appears only in its invented logo", "help",
         "Muhd Haziq Ramli", [item("Certified Telemetry Steward", "Kelisa Telemetry Guild", "2026-02-06", "2029-02-05", "KTG-S-02216")], ["new_certification"])

    # ---------- look-alikes that must be blocked
    # L17
    badge = (560, 800)
    case(badge, """.pg{font-family:Inter;background:#fff;text-align:center;border:1px solid #bbb}.ho{width:90px;height:16px;border-radius:9px;background:#c9c9c9;margin:20px auto 22px}.ev{background:#26215c;color:#fff;padding:20px;margin-top:24px;font-size:24px;font-weight:700}.ev small{display:block;font-size:15px;font-weight:400;margin-top:6px}
.n{font-size:42px;font-weight:700;margin:40px 0 6px}.o{font-size:18px;color:#555}.r{display:inline-block;background:#f0b429;padding:9px 30px;font-size:20px;font-weight:700;margin:24px 0 24px}.z{font-size:15px;line-height:1.7}""",
         f"""<div class="pg"><div class="ho"></div>{logo("dynatrace-word", 54, style="margin:auto")}<div class="ev">Observability Community Day<small>14 October 2026, Bangsar South, Kuala Lumpur</small></div>
<div class="n">Farah Zainal</div><div class="o">Jelutong Payments</div><div class="r">ATTENDEE</div><div class="z">Workshop: Get ready for Dynatrace Professional, Room 3, 14:00<br>Pass no. OCD-26-0418, valid until 14 October 2026</div>{stamp(badge, "left:24px;bottom:42px")}{line(DYN, "font-size:9.8px")}</div>""",
         "png", "blocked", "wordmark logo", "An event badge with a name, a certification name, a date, a number and “valid until”, but it certifies nothing", "block", scale=2)

    # L18
    case(LTR, """.pg{font-family:Carlito;font-size:16.5px;line-height:1.5}.h{background:#f3f0ea;padding:44px 56px;height:290px}.h h1{font-size:37px;line-height:1.15;margin-top:28px;max-width:640px}.b{padding:28px 56px;display:grid;grid-template-columns:1fr 250px;gap:44px}h2{font-size:20px;color:#a60000;margin:0 0 6px}p{margin-bottom:16px}ul{padding-left:19px;margin-bottom:18px}
table{border-collapse:collapse;width:100%;font-size:15px}td{border-bottom:1px solid #ccc;padding:7px 0}.k{background:#f7f7f7;padding:20px}""",
         f"""<div class="pg"><div class="h"><div style="display:flex;gap:26px;align-items:center">{logo("redhat-word", 104)}{logo("ansible", 84)}</div><h1>Four days to get ready for your Ansible specialist exam</h1></div>
<div class="b"><div><h2>Who it is for</h2><p>System administrators who already write playbooks and want to earn the {RHS} credential.</p><h2>What you will practise</h2><ul><li>Building and testing collections</li><li>Running content in execution environments</li><li>Keeping inventories and secrets tidy</li></ul>
<h2>Dates in 2027</h2><table><tr><td>Penang</td><td>11 to 14 January 2027</td></tr><tr><td>Johor Bahru</td><td>8 to 11 March 2027</td></tr><tr><td>Online</td><td>17 to 20 May 2027</td></tr></table></div>
<div class="k"><h2>Good to know</h2><p>Course code: AAP-PREP-4<br>Fee: RM 6,800 a person<br>Class size: up to 12</p><h2>Your trainer</h2><p>Gunasekaran Pillay has taught automation since 2015 and is a {RHCE}.</p><h2>Please note</h2><p>The exam is booked and paid for separately. This course does not award a certification.</p></div></div>
{stamp(LTR, "left:56px;bottom:46px")}{line(RH)}</div>""",
         "pdf", "blocked", "wordmark logo", "A course brochure with real logos, two certification names, dates, a code and a trainer who is certified", "block")

    # L19
    case(A4P, """.pg{font-family:Caladea;font-size:16px;line-height:1.55;padding:46px 54px}.m{display:flex;align-items:center;justify-content:space-between;border-bottom:4px solid #222;padding-bottom:16px;height:100px}.m h1{font-size:33px;line-height:1.1}.m small{font-size:14px;font-weight:400}
.g{display:grid;grid-template-columns:1fr 1fr;gap:34px;margin-top:26px}h2{font-size:22px;line-height:1.25;margin-bottom:8px}p{margin-bottom:14px}.bx{background:#f3ece2;padding:18px 22px;margin-bottom:20px}""",
         f"""<div class="pg"><div class="m"><h1>Selasih Digital Partner News<br><small>Issue 14, 30 November 2026</small></h1></div>
<div style="display:flex;gap:30px;align-items:center;margin-top:30px">{logo("anthropic", 66)}<div><h2 style="margin:0">Congratulations to our newest architect</h2></div></div>
<div class="g"><div><p>Vimala Devi from our Cyberjaya office is now a {CCA}. She passed on 18 November 2026, and the credential is good for one year.</p><p>“I built three small projects first, and that helped more than any reading,” she told us.</p><p>Vimala joins eleven colleagues who already hold the title. Our aim is twenty by the end of June 2027.</p><h2>Study group</h2><p>We meet on Thursdays at 5 pm in the Rambutan room. Bring one question and one thing that broke.</p></div>
<div><div class="bx"><h2>By the numbers</h2><p style="margin:0">12 certified architects<br>4 customer projects live<br>1 very tired coffee machine</p></div><h2>Customer story</h2><p>A logistics company in Port Klang now answers shipping questions in minutes. The team set clear limits on what the assistant may promise, and a person still approves refunds.</p><h2>Next issue</h2><p>Send your news to the editor, Terence Mah, by 15 January 2027.</p></div></div>
{stamp(A4P, "right:54px;bottom:50px")}{line(ANT)}</div>""",
         "pdf", "blocked", "symbol logo", "A partner newsletter that says “Congratulations” and reports a colleague’s certification, with a name, pass date and validity, but it is only news", "block")

    # ---------- resume
    # L20
    def skill(key, label): return f'<div>{logo(key, 34)}<span>{label}</span></div>'
    case(A4P, """.pg{font-family:Inter;font-size:14px;line-height:1.5}.h{padding:44px 54px 22px;border-bottom:1px solid #ccc}.h h1{font-size:33px;line-height:1.2}.b{padding:20px 54px}h2{font-size:15px;color:#7a3e9d;margin:20px 0 8px}.k{display:grid;grid-template-columns:repeat(5,1fr);gap:14px 8px}.k div{display:flex;align-items:center;gap:9px;font-size:12.5px}ul{padding-left:18px;margin:4px 0 10px}""",
         f"""<div class="pg"><div class="h"><h1>Balqis Humaira Saad</h1>DevOps engineer, Seremban</div><div class="b"><p>I look after build and release tooling, and I like making deployments boring.</p>
<h2>Skills</h2><div class="k">{skill("docker", "Docker")}{skill("kubernetes", "Kubernetes")}{skill("terraform", "Terraform")}{skill("python", "Python")}{skill("ansible", "Ansible")}{skill("jenkins", "Jenkins")}{skill("dynatrace", "Dynatrace")}{skill("grafana", "Grafana")}{skill("claude", "Claude")}{skill("nvidia", "NVIDIA GPU")}</div>
<h2>Certifications</h2><ul><li>{CJE}, CloudBees (2024)</li><li>Dynatrace Associate, Dynatrace (2025)</li></ul>
<h2>Experience</h2><b>Senior DevOps Engineer, Mengkuang Software</b>, 2022 to now<ul><li>Moved 60 services to one shared pipeline.</li><li>Patches GPU servers with Ansible every month.</li><li>Set up alerts that cut night calls by half.</li></ul><b>Systems Engineer, Teratai Networks</b>, 2018 to 2022<ul><li>Ran Linux servers for 25 customers.</li><li>Wrote Python tools for backups and reports.</li></ul>
<h2>Learning next</h2><p>Reading for {RHCE}, exam not booked yet.</p><h2>Education</h2><p>Bachelor of Computer Science, 2018</p></div>{stamp(A4P, "right:54px;bottom:46px")}{line("CloudBees or Dynatrace")}</div>""",
         "pdf", "resume", "text", "Ten product logos decorate the skills, but only two certifications are held; a third is only being studied for", "read",
         "Balqis Humaira Saad", [item(CJE, CLB), item("Dynatrace Associate", DYN)], ["no_certificate_yet", "confirm_expiry"])

# ---------- the invented provider's logo, turned into a picture
INVENTED = ""
INVENTED_HTML = """<style>body{margin:0;background:transparent}#k{display:inline-flex;gap:22px;align-items:center;padding:4px;color:#0d4b57;font:700 34px/1.08 Inter}</style>
<div id="k"><svg width="120" height="92" viewBox="0 0 120 92"><path d="M4 46Q42 4 84 40L114 18Q104 46 114 74L84 52Q42 88 4 46Z" fill="#0d8a92"/><circle cx="29" cy="41" r="6" fill="#fff"/><path d="M40 50h7v-11h8v17h8v-10h6" fill="none" stroke="#fff" stroke-width="4"/></svg><div>Kelisa<br>Telemetry Guild</div></div>"""

# ---------- picture damage
def warp(im, corners, W, H, table):
    h, w = im.shape[:2]; m = cv2.getPerspectiveTransform(np.float32([[0, 0], [w, 0], [w, h], [0, h]]), np.float32(corners))
    mask = cv2.GaussianBlur(cv2.warpPerspective(np.ones((h, w), np.float32), m, (W, H)), (0, 0), 1.2)[..., None]
    return cv2.warpPerspective(im, m, (W, H), flags=cv2.INTER_AREA).astype(np.float32) * mask + np.float32(table) * (1 - mask)

def finish(out, noise, blur, quality):
    out = cv2.GaussianBlur(np.clip(out + np.random.normal(0, noise, out.shape), 0, 255).astype(np.uint8), (0, 0), blur)
    return cv2.imencode(".jpg", out, [cv2.IMWRITE_JPEG_QUALITY, quality])[1].tobytes()

def handheld(im):
    """Phone photo on a grey table: leaning page, a hand-sized shadow and a lamp reflection."""
    h, w = im.shape[:2]; W, H = w + 240, h + 220; out = warp(im, [[90, 130], [W - 120, 60], [W - 70, H - 110], [140, H - 50]], W, H, (92, 88, 84))
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    shadow = 1 - .33 / (1 + np.exp((x * .5 + (H - y) - H * .42) / 60)); lamp = 60 * np.exp(-((x - W * .78) ** 2 + (y - H * .33) ** 2) / (2 * 150 ** 2))
    return finish((out * shadow[..., None] + lamp[..., None]) * np.float32([.9, .97, 1]), 4, 1.0, 74)

def curled(im):
    """Phone photo of a page that doesn't lie flat, in cool light."""
    h, w = im.shape[:2]; y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    im = cv2.remap(im, x, y + 16 * np.sin(x / w * np.pi * 1.4) - 8, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    bands = 1 - .13 * np.sin(x / w * np.pi * 1.4 + .5) ** 2; im = np.clip(im * bands[..., None], 0, 255).astype(np.uint8)
    W, H = w + 200, h + 200; out = warp(im, [[120, 70], [W - 60, 110], [W - 110, H - 60], [60, H - 100]], W, H, (58, 74, 66))
    return finish(out * np.float32([1.04, .97, .9]) * .93, 5, 1.1, 72)

def flatbed(im):
    """Colour scan, a little crooked, with a grey edge."""
    h, w = im.shape[:2]; out = cv2.warpAffine(im, cv2.getRotationMatrix2D((w / 2, h / 2), 1.1, .965), (w, h), borderValue=(214, 216, 216)).astype(np.float32)
    out[:, -26:] *= np.linspace(1, .45, 26)[None, :, None]
    return finish(out * .93 + np.float32([10, 13, 16]), 7, .7, 66)

def folded(im):
    """Colour scan of a page folded in half, then shrunk."""
    h, w = im.shape[:2]; x = np.arange(w, dtype=np.float32); c = w * .5
    fold = 1 - .30 * np.exp(-np.abs(x - c) / 5) - .08 * (x > c) * np.exp(-(x - c) / 130)
    out = im * fold[None, :, None]; out = cv2.resize(out, None, fx=.72, fy=.72, interpolation=cv2.INTER_AREA)
    return finish(out, 5, .5, 52)

FX = dict(handheld=handheld, curled=curled, flatbed=flatbed, folded=folded)

# Stops the build if anything overlaps, touches the SPECIMEN box or leaves the page.
CHECK = """()=>{const bad=[],pg=document.querySelector('.pg').getBoundingClientRect(),all=[];
const w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);let n;
while(n=w.nextNode()){if(!n.textContent.trim())continue;const r=document.createRange();r.selectNodeContents(n);for(const b of r.getClientRects())all.push([n.textContent.trim().slice(0,30),b,n]);}
for(const e of document.querySelectorAll('img,.pg svg,.stamp'))all.push([e.className.baseVal??e.className??'',e.getBoundingClientRect(),e]);
all.forEach(([t,b,e],i)=>{if(b.left<-1||b.top<-1||b.right>pg.right+1||b.bottom>pg.bottom+1)bad.push('outside: '+t);
for(const [u,c,f] of all.slice(i+1)){if(e===f||f.contains?.(e)||e.contains?.(f))continue;const x=Math.min(b.right,c.right)-Math.max(b.left,c.left),y=Math.min(b.bottom,c.bottom)-Math.max(b.top,c.top);
if(x>2&&y>(e.tagName||f.tagName?2:6))bad.push(`overlap: ${t||'picture'} / ${u||'picture'}`);}});return bad}"""

def main():
    global INVENTED
    np.random.seed(77)
    fetch_logos(); OUT.mkdir(exist_ok=True)
    for old in OUT.glob("L[0-9][0-9].*"): old.unlink()
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROMIUM if Path(CHROMIUM).exists() else None)
        pg = b.new_page(viewport=dict(width=700, height=200), device_scale_factor=3); pg.set_content(INVENTED_HTML)
        INVENTED = "data:image/png;base64," + base64.b64encode(pg.locator("#k").screenshot(omit_background=True)).decode(); pg.close()
        build(); problems = []
        for c in CASES:
            w, h = c["size"]; c["file"] = f"{c['id']}.{c['kind']}"; path = OUT / c["file"]
            pg = b.new_page(viewport=dict(width=w, height=h), device_scale_factor=c["scale"])
            pg.set_content(f"<!doctype html><meta charset=utf-8><style>{BASE}.pg{{width:{w}px;height:{h}px}}{c['css']}</style>{c['body']}")
            pg.evaluate("Promise.all([document.fonts.ready,...[...document.images].map(i=>i.decode())])")
            problems += [f"{c['id']} {x}" for x in pg.evaluate(CHECK)]
            if c["kind"] == "pdf": pg.pdf(path=str(path), width=f"{w}px", height=f"{h}px", print_background=True)
            else:
                shot = pg.locator(".pg").screenshot()
                path.write_bytes(FX[c["fx"]](cv2.imdecode(np.frombuffer(shot, np.uint8), cv2.IMREAD_COLOR)) if c["fx"] else shot)
            pg.close()
        b.close()
    keep = ("id", "file", "level", "trick", "outcome", "name", "items", "flags", "provider_shown")
    (HERE / "answers-logo.json").write_text(json.dumps([{k: c[k] for k in keep} for c in CASES], indent=1, ensure_ascii=False) + "\n")
    print(len(CASES), "files"); print("\n".join(problems))
    if problems: raise SystemExit(1)

if __name__ == "__main__": main()
