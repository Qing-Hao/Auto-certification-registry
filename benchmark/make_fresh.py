"""Builds the fresh blind test set: samples-fresh/F01..F30 and answers-fresh.json.

Written without looking at the reader, its tests or any of its results. The logos, the
SPECIMEN box and the bottom line come from make_logos.py; layouts, wording and people are
new. Page designs are our own and copy no provider's certificate. Every person, ID,
signatory, company and unlisted provider is invented, and every page says SPECIMEN.
Run: python make_fresh.py
"""
import io, json, random
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

import make_logos as L
from make_logos import BASE, CHROMIUM, item, line, logo, stamp

HERE = Path(__file__).parent
OUT = HERE / "samples-fresh"
L.LOGOS.clear()
L.LOGOS.update({
    "cloudbees": ("simple-icons", "cloudbees.svg", None),
    "cncf": ("simple-icons", "cncf.svg", None),
    "redhat": ("simple-icons", "redhat.svg", None),
    "jenkins": ("devicon", "jenkins/jenkins-original.svg", None),
    "kubernetes": ("devicon", "kubernetes/kubernetes-original.svg", None),
    "redhat-word": ("devicon", "redhat/redhat-original-wordmark.svg", None),
    "dynatrace-word": ("devicon", "dynatrace/dynatrace-original-wordmark.svg", "0 51 128 26"),
    "dynatrace": ("devicon", "dynatrace/dynatrace-original.svg", None),
    "nvidia-word": ("lobehub", "nvidia-text.svg", None),
    "nvidia": ("lobehub", "nvidia-color.svg", "0 3.6 24 16.8"),
    "anthropic-word": ("lobehub", "anthropic-text.svg", None),
    "claude": ("lobehub", "claude-color.svg", None),
})

DYN, WOR, CLB, RH, NV, ANT = "Dynatrace", "Workato", "CloudBees", "Red Hat", "NVIDIA", "Anthropic"
CNCF = "Cloud Native Computing Foundation"
CJE = "Certified Jenkins Engineer"
RHS = "Red Hat Certified Specialist in Developing Automation with Ansible Automation Platform"
RHCE = "Red Hat Certified Engineer"
RHCSA = "Red Hat Certified System Administrator"
AIIO = "NVIDIA-Certified Associate: AI Infrastructure and Operations"
GENL = "NVIDIA-Certified Associate: Generative AI LLMs"
AII = "NVIDIA-Certified Professional: AI Infrastructure"
AIO = "NVIDIA-Certified Professional: AI Operations"
CCA = "Claude Certified Architect – Foundations"
CCD = "Claude Certified Developer – Foundations"
CKA = "Certified Kubernetes Administrator"
A4L, A4P, LTL, LTP, PHONE = (1123, 794), (794, 1123), (1056, 816), (816, 1056), (430, 932)
OTHER = '<div class="spec" style="%s">TEST SPECIMEN with invented details. Not a real document.</div>'

# ---------- page parts
def pen(seed, width=160, colour="#22315c"):
    """An illegible signature: a tall first loop, a run of small waves, and a stroke under it."""
    r = random.Random(seed); d = f"M14 44C{r.randint(2, 20)} {r.randint(0, 10)} {r.randint(30, 46)} {r.randint(0, 8)} {r.randint(24, 32)} 48"; x = 32
    for _ in range(r.randint(4, 7)):
        s = r.uniform(9, 17); d += f"q{s * .4:.0f} {-r.uniform(10, 24):.0f} {s * .7:.0f} {-r.uniform(0, 4):.0f}t{s * .4:.0f} {r.uniform(1, 5):.0f}"; x += s * 1.1
    d += f"M{r.randint(10, 26)} {r.randint(53, 57)}L{x + r.randint(14, 34):.0f} {r.randint(47, 54)}"
    return f'<svg width="{width}" height="{width * .44:.0f}" viewBox="0 0 160 71" style="display:block"><path d="{d}" fill="none" stroke="{colour}" stroke-width="{r.uniform(1.6, 2.6):.1f}" stroke-linecap="round"/></svg>'

def seal(size, colour, ribbon=False, points=28):
    """A plain embossed-looking seal with no lettering."""
    p = " ".join(f"{60 + (50 if i % 2 else 45) * np.cos(np.pi * i / points):.1f},{52 + (50 if i % 2 else 45) * np.sin(np.pi * i / points):.1f}" for i in range(2 * points))
    tail = f'<path d="M36 88L26 138L44 126L56 140L60 98L64 140L76 126L94 138L84 88Z" fill="{colour}" opacity=".75"/>' if ribbon else ""
    return (f'<svg width="{size}" height="{size * (1.2 if ribbon else .9):.0f}" viewBox="0 0 120 {144 if ribbon else 104}" style="display:block">{tail}<polygon points="{p}" fill="{colour}"/>'
            '<circle cx="60" cy="52" r="36" fill="none" stroke="#fff" stroke-width="1.6"/><circle cx="60" cy="52" r="31" fill="none" stroke="#fff" stroke-width=".8" stroke-dasharray="2 3"/>'
            '<path d="M46 53l10 10 19-22" fill="none" stroke="#fff" stroke-width="5"/></svg>')

CASES = []
def case(size, css, body, kind, level, shown, trick, outcome, name=None, items=(), flags=(), fx=None, scale=1.6):
    CASES.append(dict(id=f"F{len(CASES)+1:02d}", size=size, css=css, body=body, kind=kind, level=level, trick=trick, outcome=outcome,
                      name=name, items=list(items), flags=list(flags), provider_shown=shown, fx=fx, scale=scale))

def certificates():
    # F01
    case(A4L, """.pg{font-family:Caladea;padding:26px}.o{border:2px solid #23395b;padding:6px;height:716px}.i{border:1px solid #23395b;height:100%;padding:40px 60px 0;text-align:center}
h1{font-size:33px;letter-spacing:5px;font-weight:400;color:#23395b;margin:30px 0 22px}p{font-size:18px;color:#444}.n{font-size:43px;margin:14px 0 18px}.c{font-size:31px;font-weight:700;color:#23395b;margin:12px 0 0}
.f{display:grid;grid-template-columns:1fr 1fr 1fr;align-items:end;margin-top:52px;font-size:15.5px;line-height:1.6}.f>*{justify-self:center}.f .r{text-align:left}""",
         f"""<div class="pg"><div class="o"><div class="i">{logo("dynatrace-word", 46, style="margin:auto")}<h1>CERTIFICATE OF ACHIEVEMENT</h1><p>This is to certify that</p><div class="n">Nurul Syazwani binti Ibrahim</div>
<p>has successfully passed the examination and is recognised as a</p><div class="c">Dynatrace Associate</div>
<div class="f"><div>{pen(1)}<div style="border-top:1px solid #888;padding-top:4px">Bernadette Kowalczyk<br>Director, Certification</div></div>{seal(104, "#b08d3c", True)}<div class="r">Date of issue: 12 February 2026<br>Expiry date: 12 February 2028<br>Certificate ID: DTA-2026-03817</div></div></div></div>
{stamp(A4L, "left:48px;top:48px", 3.6, .024)}{line(DYN, "bottom:7px")}</div>""",
         "pdf", "plain", "wordmark logo", "Ordinary centred certificate with a seal and one signature", "read",
         "Nurul Syazwani binti Ibrahim", [item("Dynatrace Associate", DYN, "2026-02-12", "2028-02-12", "DTA-2026-03817")])

    # F02
    case(A4L, """.pg{font-family:'Liberation Sans';padding:64px 70px;background:#fff linear-gradient(115deg,transparent 78%,#e3e9f7 78% 84%,#c4d0ee 84% 91%,#8fa4d8 91%)}.b{display:flex;align-items:center;gap:14px;font-size:27px;font-weight:700}
h1{font-size:46px;margin:62px 0 6px}.s{font-size:19px;color:#555}.n{font-size:39px;margin:46px 0 10px;border-bottom:1px solid #999;width:620px;padding-bottom:10px}.t{font-size:18px;color:#333;width:620px;line-height:1.5}
.f{display:flex;gap:46px;margin-top:44px;font-size:17px}.f b{display:block;margin-top:4px;font-size:18px}""",
         f"""<div class="pg"><div class="b">{logo("dynatrace", 58)}Dynatrace</div><h1>Dynatrace Professional</h1><div class="s">Professional certification</div><div class="n">Ong Boon Kiat</div>
<div class="t">Passed the written paper and the hands-on task, and has met all requirements of the Professional level.</div>
<div class="f"><div>Issued<b>November 3, 2025</b></div><div>Valid until<b>November 3, 2027</b></div><div>Certificate no.<b>5527-DP</b></div></div><div style="margin-top:34px;font-size:14px">{pen(2, 130)}Hollis Abernethy, Vice President, Education</div>
{stamp(A4L, "right:40px;top:40px", 3.2, .03)}{line(DYN, "right:auto;left:70px")}</div>""",
         "jpg", "plain", "symbol logo", "Phone photo of a printed certificate on a wooden table", "read",
         "Ong Boon Kiat", [item("Dynatrace Professional", DYN, "2025-11-03", "2027-11-03", "5527-DP")], fx="table")

    # F03
    case((1200, 850), """.pg{font-family:Inter;background:#fff;padding:0 70px}.w{margin:0 -70px;background:#fdeee4;padding:44px 70px;font-size:27px;font-weight:700;color:#8a3d10}.w small{display:block;font-size:17px;font-weight:400;margin-top:4px}
.g{display:grid;grid-template-columns:1fr 270px;margin-top:70px}h1{font-size:44px;font-weight:600;line-height:1.2}.p{font-size:20px;color:#444;line-height:1.6;margin-top:16px;max-width:600px}.c{font-size:34px;font-weight:700;color:#8a3d10;margin:30px 0 0}.f{border-left:2px solid #f0b48f;padding-left:28px;font-size:19px;line-height:1.4}.f p{margin-bottom:26px}.f i{display:block;font-style:normal;font-size:15px;color:#777}""",
         f"""<div class="pg"><div class="w">Workato<small>Certificate</small></div><div class="g"><div><h1>Sangeetha Krishnan</h1><div class="p">has passed the certification exam and can now use the title</div><div class="c">Automation Pro I</div>
<div style="margin-top:80px;font-size:16px;line-height:1.4">{pen(3, 170)}Priscila Montenegro<br>Head of Training</div></div><div class="f"><p><i>Issued</i>22 May 2026</p><p><i>Expires</i>22 May 2028</p><p><i>Certificate ID</i>8813042</p></div></div>
{stamp((1200, 850), "right:56px;top:40px", 3.4, .024)}{line(WOR)}</div>""",
         "png", "plain", "text", "Certificate downloaded as a picture", "read",
         "Sangeetha Krishnan", [item("Automation Pro I", WOR, "2026-05-22", "2028-05-22", "8813042")], scale=1.25)

    # F04
    case(LTL, """.pg{font-family:FreeSerif;padding:44px}.r{border:9px double #6b4a7c;height:706px;padding:54px 64px 0;text-align:center}.k{font-size:22px;color:#333}.n{font-size:50px;letter-spacing:2px;margin:20px 0}.c{font-size:42px;font-weight:700;margin:18px 0 10px;color:#4b2f5b}
.d{font-size:19px;margin-top:36px;line-height:1.6}.g{display:flex;justify-content:space-between;margin-top:44px;font-size:16px;text-align:left}""",
         f"""<div class="pg"><div class="r"><div class="k" style="font-size:28px;letter-spacing:1px">Workato</div><div class="k" style="margin-top:48px">Let it be known that</div><div class="n">Kaviarasu</div><div class="k">having passed the required exam, is certified at the level of</div><div class="c">Automation Pro II</div>
<div class="d">Certified: Aug 19, 2025<br>Certified through: Aug 19, 2027<br>Credential: 7Fq29LmXe4</div><div class="g"><div>{pen(4, 170)}Gideon Straker<br>Chief Learning Officer</div><div>{pen(5, 170)}Annika Lindgren<br>Certification Manager</div></div></div>
{stamp(LTL, "right:70px;top:72px", 3.4, .026)}{line(WOR, "bottom:16px")}</div>""",
         "pdf", "plain", "text", "Clean scan saved as a PDF, so the page is a picture; the holder has a single name", "read",
         "Kaviarasu", [item("Automation Pro II", WOR, "2025-08-19", "2027-08-19", "7Fq29LmXe4")], fx="scanapp")

    # F05
    case(A4P, """.pg{font-family:Carlito}.h{background:#3f2a56;color:#fff;height:210px;padding:54px 64px;font-size:34px;font-weight:700}.h small{display:block;font-size:19px;font-weight:400;margin-top:6px}.b{padding:70px 64px;font-size:21px;line-height:1.5}
.n{font-size:43px;font-weight:700;margin:4px 0 40px;line-height:1.2}.c{font-size:36px;color:#3f2a56;font-weight:700;margin:4px 0 40px;line-height:1.2}.l{border-left:5px solid #b9a5cf;padding-left:22px;margin-top:20px}""",
         f"""<div class="pg"><div class="h">Workato<small>Certification programme</small></div><div class="b">Name<div class="n">Chua Yi Ling, Stephanie</div>Certification<div class="c">Automation Pro III</div>
<div class="l">Issue date: June 5, 2026<br>Valid for two years from the issue date.<br>Certificate number: AP3-00862</div>
<div style="margin-top:80px;font-size:17px">{pen(6, 190)}Tobias Achterberg<br>Certification Board</div></div>{stamp(A4P, "right:48px;top:66px", 3.0, .028)}{line(WOR)}</div>""",
         "pdf", "hard", "text", "No expiry date is printed, only a validity period of two years; the name has a comma", "read",
         "Chua Yi Ling, Stephanie", [item("Automation Pro III", WOR, "2026-06-05", "2028-06-05", "AP3-00862")])

    # F06
    case(A4L, """.pg{font-family:'DejaVu Serif';padding:58px 70px 0 130px;background:#fdfdfb}.t{display:flex;align-items:center;gap:20px;font-size:25px}h1{font-size:41px;font-weight:400;margin:54px 0 30px}.p{font-size:17px;line-height:1.9;max-width:800px}.p b{font-size:28px}
table{margin-top:34px;font-size:17px;border-collapse:collapse}td{padding:5px 34px 5px 0}.g{position:absolute;right:80px;bottom:80px;font-size:14px;line-height:1.5}""",
         f"""<div class="pg"><div class="t">{logo("jenkins", 84)}CloudBees</div><h1>Certified Jenkins Engineer</h1><div class="p"><b>K. Thinagaran</b><br>sat and passed the Certified Jenkins Engineer exam and has been entered in the list of certified engineers.</div>
<table><tr><td>Certification date</td><td>18-10-2024</td></tr><tr><td>Valid until</td><td>18-10-2027</td></tr><tr><td>Certificate no.</td><td>CB/CJE/24/1187</td></tr></table>
<div class="g">{pen(7, 180, "#111")}Ingeborg Salvesen<br>Certification Registrar</div>{stamp(A4L, "right:60px;top:56px", 3.4, .026)}{line(CLB)}</div>""",
         "jpg", "plain", "text", "Office scan of a page with filing holes; day-first dates that can only be read one way; the first name is an initial", "read",
         "K. Thinagaran", [item(CJE, CLB, "2024-10-18", "2027-10-18", "CB/CJE/24/1187")], fx="punched")

    # F07
    case(A4P, """.pg{font-family:'Liberation Serif';padding:80px 84px;text-align:center}.b{display:flex;flex-direction:column;align-items:center;gap:6px;font-size:27px}.k{font-size:20px;color:#444;margin-top:46px;line-height:1.5}.n{font-size:41px;margin-top:14px}.c{font-size:30px;font-weight:700;line-height:1.35;margin-top:16px}
.d{margin-top:54px;font-size:19px;line-height:1.75}.g{display:flex;justify-content:space-around;align-items:end;margin-top:56px;font-size:16px;line-height:1.4}""",
         f"""<div class="pg"><div class="b">{logo("redhat", 74, "#26474e")}Red Hat</div><div class="k">confirms that</div><div class="n">Wan Ahmad Fikri Wan Hassan</div><div class="k" style="margin-top:22px">has met every requirement and holds the certification</div><div class="c">{RHS}</div>
<div class="d">Certified on 27 August 2025<br>Certification expires on 27 August 2028<br>Certification ID 330-517-286</div><div class="g"><div>{pen(8, 180)}Leopoldine Hargreave<br>Director, Global Certification</div>{seal(110, "#26474e")}</div>
{stamp(A4P, "left:40px;top:40px", 3.2, .026)}{line(RH)}</div>""",
         "pdf", "plain", "text", "Ordinary portrait certificate with a very long certification name", "read",
         "Wan Ahmad Fikri Wan Hassan", [item(RHS, RH, "2025-08-27", "2028-08-27", "330-517-286")])

    # F08
    def sheet(cert, start, end, number, seed):
        return f"""<div class="pg"><div class="s"></div>{logo("redhat-word", 104)}<div class="k">The following person is certified</div><div class="n">Theresa Anne D'Cruz</div><div class="c">{cert}</div>
<div class="f"><div><i>Certified</i>{start}</div><div><i>Expires</i>{end}</div><div><i>Number</i>{number}</div></div><div class="g">{pen(seed, 170)}Matthias Oberlander, Certification Programme</div>{stamp(A4L, "right:52px;top:52px", 3.4, .028)}{line(RH)}</div>"""
    case(A4L, """.pg{font-family:Inter;padding:52px 90px}.s{position:absolute;left:0;top:0;bottom:0;width:26px;background:#5d6b78}.k{font-size:18px;color:#666;margin-top:46px}.n{font-size:44px;font-weight:600;margin:10px 0 26px}.c{font-size:30px;padding:14px 0;border-top:1px solid #aab3bb;border-bottom:1px solid #aab3bb}
.f{display:flex;gap:90px;margin-top:40px;font-size:21px}.f i{display:block;font-style:normal;font-size:14px;color:#666;margin-bottom:4px}.g{margin-top:44px;font-size:14px}""",
         sheet(RHCSA, "Mar 14, 2024", "Mar 14, 2027", "215-640-093", 9) + sheet(RHCE, "Nov 21, 2024", "Nov 21, 2027", "228-905-417", 10),
         "pdf", "hard", "wordmark logo", "Two certificates of the same person in one PDF, one on each page; the name has an apostrophe", "read",
         "Theresa Anne D'Cruz", [item(RHCSA, RH, "2024-03-14", "2027-03-14", "215-640-093"), item(RHCE, RH, "2024-11-21", "2027-11-21", "228-905-417")])

    # F09
    case(LTL, """.pg{font-family:Inter;padding:60px 70px;background:#fcfcfc}.h{display:flex;justify-content:space-between}h1{font-size:33px;line-height:1.3;margin:64px 0 34px;max-width:760px}.n{font-size:36px;font-weight:600;color:#3d6b00}.t{font-size:18px;color:#444;margin-top:8px;line-height:1.5}
.f{display:grid;grid-template-columns:190px 1fr;margin-top:40px;font-size:19px;row-gap:10px}.f span{color:#666}""",
         f"""<div class="pg">{logo("nvidia", 74)}<h1>{AIIO}</h1><div class="n">Mohamad Rizal bin Che Mat</div><div class="t">earned this certification by passing a proctored online exam.</div>
<div class="f"><span>Issued</span><div>17 Apr 2026</div><span>Expires</span><div>17 Apr 2028</div><span>Certificate ID</span><div>61180734</div><span>Exam language</span><div>English</div></div><div style="margin-top:40px;font-size:15px">{pen(11, 150)}Rosalind Eberhardt, Certification Lead</div>
{stamp(LTL, "right:56px;top:52px", 3.2, .03)}{line(NV)}</div>""",
         "jpg", "hard", "symbol logo", "Phone photo of a computer screen showing the certificate, with fine screen stripes and a reflection", "read",
         "Mohamad Rizal bin Che Mat", [item(AIIO, NV, "2026-04-17", "2028-04-17", "61180734")], fx="monitor", scale=1.4)

    # F10
    case(A4P, """.pg{font-family:'Liberation Sans';padding:64px 72px;text-align:center}h1{font-size:44px;letter-spacing:3px;margin-top:44px}em{color:#555;font-size:.8em}.k{font-size:20px;line-height:1.5;margin-top:36px}.n{font-size:41px;font-weight:700;margin-top:20px}.c{text-wrap:balance;font-size:29px;font-weight:700;line-height:1.35;margin:20px 0 48px;color:#335c00}
table{width:100%;font-size:18px;text-align:left;border-collapse:collapse}td{border-top:1px solid #aaa;padding:11px 6px;line-height:1.4}.g{display:flex;justify-content:center;margin-top:46px;font-size:15px;line-height:1.5}""",
         f"""<div class="pg">{logo("nvidia-word", 36, style="margin:auto")}<h1>SIJIL</h1><em style="font-size:22px">Certificate</em><div class="k">Dengan ini disahkan bahawa<br><em>We hereby certify that</em></div><div class="n">Lim Siew Hoon</div>
<div class="k" style="margin-top:24px">telah lulus peperiksaan dan dianugerahkan pensijilan<br><em>has passed the examination and is awarded the certification</em></div><div class="c">{GENL}</div>
<table><tr><td>Tarikh dikeluarkan<br><em>Date of issue</em></td><td>15 Ogos 2026<br><em>15 August 2026</em></td></tr><tr><td>Tarikh tamat tempoh<br><em>Date of expiry</em></td><td>15 Ogos 2028<br><em>15 August 2028</em></td></tr><tr><td>No. sijil<br><em>Certificate no.</em></td><td>NCA-GENL-26-40917</td></tr></table>
<div class="g"><div>{pen(12, 170)}Dr. Henrike Vossberg<br>Pengarah Pensijilan / <em style="font-size:15px">Director of Certification</em></div></div>{stamp(A4P, "right:34px;top:34px", 3.4, .022)}{line(NV)}</div>""",
         "pdf", "hard", "wordmark logo", "Every line is in Malay and English, including the month names", "read",
         "Lim Siew Hoon", [item(GENL, NV, "2026-08-15", "2028-08-15", "NCA-GENL-26-40917")])

    # F11
    case(PHONE, """.pg{font-family:Inter;background:#000;color:#fff}.u{display:flex;justify-content:space-between;padding:14px 26px;font-size:14px;font-weight:600}.v{text-align:center;font-size:15px;font-weight:600;margin-top:16px}.v small{display:block;font-weight:400;font-size:12px;color:#aaa;margin-top:2px}
.x{position:absolute;left:0;top:300px;width:430px;height:304px;background:#fff;color:#1a1a1a;padding:20px 22px;font-family:Carlito}.x h1{font-size:18.5px;margin:30px 0 4px;white-space:nowrap}.x .n{font-size:25px;font-weight:700;margin:2px 0 16px;color:#4a7a00}.x p{font-size:12.5px;color:#555}.x .f{display:flex;justify-content:space-between;font-size:13.5px}.x .f i{display:block;font-style:normal;font-size:11px;color:#666}
.m{position:absolute;left:0;right:0;bottom:44px;display:flex;justify-content:space-around;font-size:13px;color:#ddd}""",
         f"""<div class="pg"><div class="u"><span>9:12</span><span>5G &nbsp; 78%</span></div><div class="v">Yesterday<small>8:55 PM</small></div>
<div class="x">{logo("nvidia", 40)}<h1>{AII}</h1><p>is held by</p><div class="n">Gurpreet Kaur Sandhu</div><div class="f"><span><i>Date certified</i>28 JUL 2026</span><span><i>Expiration date</i>28 JUL 2028</span><span><i>Certification number</i>AIIP-5X8D-2207</span></div>
<div style="font-size:10.5px;margin-top:14px">{pen(13, 78)}Fergus Lockhart-Bain, Exam Services</div>{stamp((430, 304), "right:0;top:0", 3.4, .036)}{line(NV, "font-size:7.2px;bottom:4px")}</div>
<div class="m"><span>Share</span><span>Like</span><span>Info</span><span>Delete</span></div></div>""",
         "png", "hard", "symbol logo", "Screenshot of a phone photo gallery with the certificate small in the middle; the gallery shows its own day and time", "read",
         "Gurpreet Kaur Sandhu", [item(AII, NV, "2026-07-28", "2028-07-28", "AIIP-5X8D-2207")], scale=3)

    # F12
    case(A4L, """.pg{font-family:'Liberation Sans';padding:56px 80px}.k{font-size:18px;color:#444;margin-top:44px}.n{font-size:42px;font-weight:700;margin:8px 0 28px}.c{font-size:31px;margin:8px 0 0;color:#2b4f00}.f{position:absolute;left:80px;right:80px;bottom:60px;border-top:2px solid #222;padding-top:18px;display:flex;justify-content:space-between;font-size:16px;line-height:1.7}""",
         f"""<div class="pg">{logo("nvidia-word", 40)}<div class="k">Be it recorded that</div><div class="n">Samuel P. Whitcombe</div><div class="k" style="margin:0">has passed the exam and is now certified:</div><div class="c">{AIO}</div>
<div style="margin-top:60px;font-size:15px;line-height:1.5">{pen(14, 190)}Beatrix Calloway<br>Senior Director, Professional Certification</div>
<div class="f"><div>Issue date: April 30, 2026<br>Expiration date: April 30, 2028</div><div>Credential ID:<br>2e9b6d04-71ac-4c5f-b3e8-60f1d7a9425c</div></div>{stamp(A4L, "right:60px;top:48px", 3.4, .028)}{line(NV)}</div>""",
         "pdf", "plain", "wordmark logo", "Ordinary certificate with a long ID and a middle initial in the name", "read",
         "Samuel P. Whitcombe", [item(AIO, NV, "2026-04-30", "2028-04-30", "2e9b6d04-71ac-4c5f-b3e8-60f1d7a9425c")])

    # F13
    case(A4P, """.pg{font-family:Caladea;padding:90px 80px;background:#fffefa}.a{display:flex;align-items:center;gap:18px;font-size:27px}.p{font-size:23px;line-height:1.75;margin-top:90px}.n{font-size:44px;margin:16px 0}.c{font-size:32px;font-weight:700;line-height:1.3;margin:18px 0}.g{display:flex;gap:60px;margin-top:80px;font-size:17px;line-height:1.4}""",
         f"""<div class="pg"><div class="a">{logo("claude", 62)}Anthropic</div><div class="p">On the 22nd of September, 2026,</div><div class="n">Yap Sook Fun</div><div class="p" style="margin:0">was awarded the certification</div><div class="c">{CCA}</div><div class="p" style="margin:0">after passing the examination in full.</div>
<div class="g"><div>{pen(15, 190)}Emeka Thornbury<br>Certification Director</div><div>{pen(16, 190)}Solveig Marchetti<br>Examinations</div></div>{stamp(A4P, "right:40px;bottom:60px", 3.2, .03)}{line(ANT)}</div>""",
         "jpg", "hard", "text", "Phone photo through a plastic sleeve; the date is in a sentence and no expiry or ID is printed", "read",
         "Yap Sook Fun", [item(CCA, ANT, "2026-09-22", None, None)], ["confirm_expiry"], fx="sleeve")

    # F14
    case((1280, 905), """.pg{font-family:Inter;background:#f4f1ea;padding:46px}.w{background:#fff;border-radius:18px;height:790px;padding:60px 76px}h1{font-size:42px;font-weight:600;margin:70px 0 10px;letter-spacing:-.5px}.s{font-size:20px;color:#666}.n{font-size:36px;margin:54px 0 0}.f{display:flex;gap:80px;margin-top:70px;font-size:20px}.f i{display:block;font-style:normal;color:#777;font-size:15px;margin-bottom:5px}""",
         f"""<div class="pg"><div class="w">{logo("anthropic-word", 28)}<h1>{CCD}</h1><div class="s">This certification has been earned by</div><div class="n">Puteri Qistina binti Megat Rosli</div><div class="f"><div><i>Earned</i>13 Oct 2026</div><div><i>Expires</i>13 Oct 2027</div><div><i>Credential ID</i>CCDF-2610-00473</div></div>
<div style="margin-top:64px;font-size:15px">{pen(17, 170)}Lucinda Farrow-Mbeki, Certification</div></div>{stamp((1280, 905), "right:76px;top:80px", 3.4, .028)}{line(ANT, "bottom:16px")}</div>""",
         "png", "plain", "wordmark logo", "Certificate downloaded as a picture", "read",
         "Puteri Qistina binti Megat Rosli", [item(CCD, ANT, "2026-10-13", "2027-10-13", "CCDF-2610-00473")], scale=1.2)

    # F15
    case(LTL, """.pg{font-family:Carlito;padding:56px 70px}.t{display:flex;justify-content:space-between;align-items:center}.t div{display:flex;align-items:center;gap:14px;font-size:22px}.m{border:1px solid #9db3dd;background:#f7f9fe;margin-top:44px;padding:40px 48px;height:420px}.k{font-size:20px;color:#444}.n{font-size:44px;font-weight:700;margin:6px 0 24px}.c{font-size:34px;color:#24509f;font-weight:700;margin-top:6px}.q{font-size:18px;margin-top:20px;line-height:1.5;color:#444}
.f{display:flex;justify-content:space-between;align-items:end;margin-top:30px;font-size:18px;line-height:1.6}""",
         f"""<div class="pg"><div class="t"><div>{logo("cncf", 44, "#24509f")}{CNCF}</div></div><div class="m">{logo("kubernetes", 84)}<div class="n" style="margin-top:22px">Dinesh a/l Rajendran</div><div class="k">completed the programme requirements and is a</div><div class="c">{CKA}</div><div class="q">The exam is practical: candidates repair and run live clusters from a terminal.</div></div>
<div class="f"><div>Issue date: 04/09/2026<br>Expiry date: 04/09/2028<br>Certificate ID: LF-9k3m7pq2wx</div><div style="font-size:15px;line-height:1.4">{pen(18, 170)}Magnus Etherington<br>Executive, Training and Certification</div></div>{stamp(LTL, "right:70px;top:46px", 3.4, .026)}{line(CNCF)}</div>""",
         "pdf", "hard", "text", "04/09/2026 could be 4 September or April 9, so it must be flagged", "read",
         "Dinesh a/l Rajendran", [item(CKA, CNCF, None, None, "LF-9k3m7pq2wx")], ["ambiguous_date"])

    # F16
    case(A4P, """.pg{font-family:FreeSans;padding:84px 70px}.h{display:flex;align-items:center;gap:16px;font-size:30px;font-weight:700;border-bottom:3px solid #444;padding-bottom:20px}h1{font-size:34px;line-height:1.3;margin:64px 0 40px}.r{font-size:23px;line-height:1.4;margin-bottom:26px}.r i{display:block;font-style:normal;font-size:17px;color:#555}""",
         f"""<div class="pg"><div class="h">{logo("redhat", 52, "#333")}Red Hat</div><h1>{RHCSA}</h1><div class="r"><i>Awarded to</i><b style="font-size:34px">LEE JIA WEN</b></div><div class="r"><i>Date awarded</i>25/02/2025</div><div class="r"><i>Valid to</i>25/02/2028</div><div class="r"><i>Certificate number</i>300-412-559</div>
<div style="margin-top:70px;font-size:17px;line-height:1.4">{pen(19, 200, "#111")}Constance Bellamy-Roy<br>Certification Operations</div>{stamp(A4P, "right:60px;bottom:70px", 3.2, .03)}{line(RH)}</div>""",
         "jpg", "plain", "text", "Phone photo in dim yellow light; the phone saved it sideways with a rotation note, as phones do; the name is in capitals", "read",
         "LEE JIA WEN", [item(RHCSA, RH, "2025-02-25", "2028-02-25", "300-412-559")], fx="dim")

def helped():
    # F17
    p = "International Board of Container Security Professionals"
    case(A4L, """.pg{font-family:'DejaVu Sans';padding:50px 80px;border-top:14px solid #7a3b1d}.h{display:flex;align-items:center;gap:18px;font-size:20px;line-height:1.3;width:480px}h1{font-size:33px;margin:14px 0 26px;color:#7a3b1d}.k{font-size:16px;color:#444;margin-top:38px}.n{font-size:33px;margin:8px 0 26px}.f{display:flex;gap:60px;font-size:16px;margin-top:34px}.f b{display:block;font-size:17px;margin-top:5px;font-weight:400}.f span{color:#666}""",
         f"""<div class="pg"><div class="h"><svg width="70" height="78" viewBox="0 0 70 78"><path d="M35 2L66 14V40Q64 64 35 76Q6 64 4 40V14Z" fill="#7a3b1d"/><path d="M20 28h30v24H20zM20 36h30M30 28v24M40 28v24" fill="none" stroke="#fff" stroke-width="2.5"/></svg>{p}</div>
<div class="k">The Board certifies that</div><div class="n">Rosnah Abd Ghani</div><div class="k" style="margin:0">has passed the Board's examination and holds the certification</div><h1>Certified Container Security Specialist</h1>
<div class="f"><div><span>Issue date</span><b>9 March 2026</b></div><div><span>Expiry date</span><b>9 March 2029</b></div><div><span>Certification no.</span><b>IBC-S-77104</b></div></div><div style="margin-top:40px;font-size:14px;line-height:1.5">{pen(20, 170)}Prof. Alaric Venn, President of the Board</div>
{stamp(A4L, "right:60px;top:50px", 3.4, .028)}{line(p)}</div>""",
         "pdf", "hard", "text", "Complete certificate from an invented provider with an official-sounding name", "help",
         "Rosnah Abd Ghani", [item("Certified Container Security Specialist", p, "2026-03-09", "2029-03-09", "IBC-S-77104")], ["new_certification"])

    # F18
    p = "Pelita Data Quality Council"
    case(A4P, """.pg{font-family:'Liberation Serif';padding:96px 86px;text-align:center}.o{font-size:31px;font-weight:700}.k{font-size:21px;margin-top:44px}.n{font-size:42px;font-style:italic;margin-top:16px}.c{font-size:34px;font-weight:700;margin-top:16px}.d{font-size:21px;line-height:1.7;margin-top:50px}.g{display:flex;justify-content:space-between;align-items:end;margin-top:70px;font-size:17px;text-align:left}""",
         f"""<div class="pg"><div class="o">{p}</div><div class="k" style="margin-top:8px">Professional Certification</div><div class="k" style="margin-top:64px">Awarded to</div><div class="n">Elizabeth Tan</div><div class="k">who passed the certification examination for</div><div class="c">Certified Data Quality Analyst</div>
<div class="d">Issued on 2 July 2026<br>Expires on 2 July 2028<br>Certificate number DQ-10593</div><div class="g"><div>{pen(21, 190, "#111")}Hjh. Maznah Tuah<br>Chairperson</div>{seal(120, "#444")}</div>{stamp(A4P, "right:36px;bottom:52px", 3.6, .02)}{line(p)}</div>""",
         "jpg", "hard", "text", "Grey photocopy of a certificate from a little-known invented provider", "help",
         "Elizabeth Tan", [item("Certified Data Quality Analyst", p, "2026-07-02", "2028-07-02", "DQ-10593")], ["new_certification"], fx="photocopy")

    # F19
    case(A4L, """.pg{font-family:Carlito;padding:60px 90px;text-align:center;background:linear-gradient(#e6eef0 0 14px,#fff 14px)}h1{font-size:42px;margin:28px 0;color:#33545c}.k{font-size:20px;color:#444}.n{font-size:42px;margin:14px 0}.c{font-size:32px;font-weight:700;margin:14px 0}.g{display:flex;justify-content:space-between;align-items:end;margin-top:54px;font-size:17px;text-align:left;line-height:1.5}""",
         f"""<div class="pg">{logo("redhat-word", 100, style="margin:auto")}<h1>Course completion</h1><div class="k">We are pleased to confirm that</div><div class="n">Aaron D. Fitzgerald</div><div class="k">finished the four-day training course</div><div class="c">Linux Basics for New Operators</div><div class="k">28 hours of lessons and practice labs</div>
<div class="g"><div>{pen(22, 170)}Ulrike Pemberton<br>Course instructor</div><div>Course dates: 11 to 14 May 2026<br>Class number: 40718</div></div>{stamp(A4L, "right:50px;top:50px", 3.4, .028)}{line(RH)}</div>""",
         "pdf", "hard", "wordmark logo", "Confirms that a course was finished; no certification is named", "help", "Aaron D. Fitzgerald")

    # F20
    case(A4L, """.pg{font-family:'Liberation Sans';padding:60px 80px}.k{font-size:20px;color:#444;margin-top:44px}#smear{font-size:42px;margin:14px 0 18px;height:52px}.c{font-size:38px;font-weight:700;margin:12px 0 36px}.f{font-size:20px;line-height:1.7}.g{position:absolute;right:90px;bottom:80px;font-size:15px}""",
         f"""<div class="pg">{logo("dynatrace-word", 50)}<div class="k">Name of certificate holder</div><div id="smear">Xxxxxx Xxxx Xxxxx</div><div class="k" style="margin-top:0">has passed the exam and is certified as</div><div class="c">Dynatrace Associate</div>
<div class="f">Issue date: 6 January 2026<br>Expiry date: 6 January 2028<br>Certificate ID: DTA-2026-00294</div><div class="g">{pen(23, 180)}Cordelia Nakashima<br>Certification Office</div>{stamp(A4L, "right:60px;top:50px", 3.4, .028)}{line(DYN)}</div>""",
         "jpg", "hard", "wordmark logo", "Phone photo where water has washed out the holder’s name; everything else can be read", "help",
         None, [item("Dynatrace Associate", DYN, "2026-01-06", "2028-01-06", "DTA-2026-00294")], fx="water")

def blocked():
    # F21
    case(PHONE, """.pg{font-family:Inter;background:#fff}.u{display:flex;justify-content:space-between;padding:12px 24px;font-size:13px}.a{display:flex;gap:12px;align-items:center;padding:14px 18px;border-top:1px solid #ddd}.o{width:46px;height:46px;border-radius:50%;background:#2f7d5b}.a b{display:block;font-size:15px}.a small{color:#777;font-size:12px}.t{padding:0 18px;font-size:15px;line-height:1.5}.t p{margin-bottom:11px}
.im{height:176px;background:linear-gradient(135deg,#2f7d5b,#a5d6b4);margin:6px 0 0;color:#fff;font-size:29px;font-weight:700;display:flex;align-items:center;justify-content:center;gap:20px}.l{padding:10px 18px;font-size:13px;color:#555;border-bottom:1px solid #ddd;display:flex;justify-content:space-between}.c{padding:11px 18px 0;font-size:14px;line-height:1.4}""",
         f"""<div class="pg"><div class="u"><span>18:26</span><span>4G &nbsp;41%</span></div><div class="a"><div class="o"></div><div><b>Rimba Cloud Services</b><small>2,318 followers, 3 days ago</small></div></div>
<div class="t"><p>Another win for the platform team! Our colleague Ashwin Pillay passed his exam on 4 December 2026 and is now a {CKA}.</p><p>That makes five certified administrators in our Penang office. If you see Ashwin this week, buy him a teh tarik.</p><p style="color:#2f6fb0">#teamrimba #kubernetes #proud</p></div>
<div class="im">{logo("kubernetes", 92)}Well done, Ashwin!</div><div class="l"><span>184 likes</span><span>22 comments</span></div><div class="c"><b>Nora Lim</b><br>So happy for you, Ashwin!</div><div class="c"><b>Faizul R.</b><br>I am next. Exam in February.</div>
{stamp(PHONE, "left:18px;bottom:34px", 3.4, .026)}{OTHER % ""}</div>""",
         "png", "blocked", "product logo only", "A company’s social post about a colleague’s certification, with the name and pass date", "block", scale=2.5)

    # F22
    case(A4P, """.pg{font-family:'Liberation Serif';padding:76px 90px;font-size:20px;line-height:1.6}.h{font-size:25px;font-weight:700;color:#7b2d43}.h small{display:block;font:15px 'Liberation Serif';color:#555}p{margin-bottom:20px}""",
         f"""<div class="pg"><div class="h">Kelab Komputer Seri Mutiara<small>14 Jalan Contoh, 10400 George Town, Pulau Pinang</small></div><p style="margin-top:50px">30 October 2026</p><p>Puan Noraini Shamsudin<br>Volunteer mentor</p><p>Dear Puan Noraini,</p><p><b>Letter of appreciation</b></p>
<p>Thank you for giving up six Saturdays to help our members study for the {RHCE} exam. Your patience and your clear examples made a hard subject feel possible.</p><p>Eleven members came to every session. Several have told us they would never have started without you.</p><p>We hope to see you at our year-end dinner, and we would love to have you back in 2027.</p>
<p style="margin-top:36px">With sincere thanks,</p>{pen(24, 190)}<p>Quah Teong Beng<br>Club President</p>{stamp(A4P, "right:50px;bottom:60px", 3.2, .028)}{OTHER % ""}</div>""",
         "pdf", "blocked", "text", "A thank-you letter to a volunteer that names a certification exam", "block")

    # F23
    case((1240, 800), """.pg{font-family:'Liberation Sans';background:#eef0f2}.b{background:#22282e;color:#fff;padding:18px 40px;font-size:18px;display:flex;justify-content:space-between}.w{background:#fff;margin:34px 40px;padding:36px 44px;height:610px}h1{font-size:27px;margin-bottom:6px}.s{font-size:17px;color:#555}.r{background:#fbe9e7;color:#8c1d12;font-size:22px;font-weight:700;padding:16px 22px;margin:26px 0}
table{font-size:17px;border-collapse:collapse;width:620px}td{padding:9px 0;border-bottom:1px solid #ddd}td+td{text-align:right}.n{font-size:16px;margin-top:22px;line-height:1.5;color:#444}""",
         f"""<div class="pg"><div class="b"><span>Candidate portal</span><span>Signed in as Hazwan Tarmizi</span></div><div class="w">{logo("nvidia-word", 24)}<h1 style="margin-top:24px">{AIO}</h1><div class="s">Exam taken on 19 November 2026</div><div class="r">Result: Fail</div>
<table><tr><td>Your score</td><td>58%</td></tr><tr><td>Score needed to pass</td><td>70%</td></tr><tr><td>Attempt</td><td>1</td></tr><tr><td>Report number</td><td>SR-2204871</td></tr></table><div class="n">You did not earn the certification this time. You can take the exam again after 14 days.</div></div>{stamp((1240, 800), "right:70px;bottom:80px", 3.2, .03)}{OTHER % ""}</div>""",
         "png", "blocked", "wordmark logo", "Exam result page that shows a fail", "block", scale=1.2)

    # F24
    case((460, 960), """.pg{font-family:'Liberation Mono';font-size:15.5px;line-height:1.5;padding:34px 30px}.c{text-align:center}.r{display:flex;justify-content:space-between}hr{border:0;border-top:2px dashed #555;margin:14px 0}""",
         f"""<div class="pg"><div class="c"><b style="font-size:21px">JAYA TEST CENTRE</b><br>Level 3, Wisma Contoh<br>Petaling Jaya<br>Tel 03-5550 0142</div><hr><div class="c"><b>OFFICIAL RECEIPT</b></div><div class="r"><span>Receipt no.</span><span>R-0088163</span></div><div class="r"><span>Date</span><span>07 Dec 2026 11:38</span></div><div class="r"><span>Cashier</span><span>Aida</span></div><hr>
Exam fee, 1 seat<br>{RHCSA}<div class="r"><span></span><span>RM 1,950.00</span></div>Locker hire<div class="r"><span></span><span>RM 5.00</span></div><hr><div class="r" style="font-size:19px;font-weight:700"><span>TOTAL</span><span>RM 1,955.00</span></div><div class="r"><span>Paid by card</span><span>**** 0000</span></div><hr>
Candidate: Chong Kah Meng<br>Exam day: 16 Jan 2027, 9.30 am<div class="c" style="margin-top:20px">Fees are not refundable.<br>Thank you, please come again.</div>{stamp((460, 960), "left:114px;bottom:44px", 3.4, .036)}{OTHER % "font-size:11px;bottom:14px"}</div>""",
         "jpg", "blocked", "text", "Photo of a crumpled till receipt for an exam fee, with a name, dates and the certification", "block", fx="crumpled", scale=2)

    # F25
    case(A4P, """.pg{font-family:Carlito;padding:60px 70px;font-size:18px;line-height:1.5}.h{display:flex;align-items:center;gap:18px;border-bottom:2px solid #336fd1;padding-bottom:16px}h1{font-size:31px;line-height:1.2}h2{font-size:21px;margin:24px 0 6px;color:#265bb0}ul{padding-left:24px}pre{font:15px/1.5 'Liberation Mono';background:#f1f4f9;padding:12px 16px;margin-top:8px}""",
         f"""<div class="pg"><div class="h">{logo("kubernetes", 66)}<h1>My revision notes<br><span style="font-size:20px;font-weight:400">{CKA} exam, week 3 of 8</span></h1></div><p style="margin-top:16px">Jocelyn Teh, started 2 November 2026</p>
<h2>Scheduling</h2><ul><li>Taints go on nodes, tolerations go on pods.</li><li>A drained node must be uncordoned afterwards. I forgot this twice.</li></ul><h2>Backups</h2><ul><li>Practise the etcd snapshot until it takes under four minutes.</li><li>Write down the certificate paths first.</li></ul><pre>kubectl get pods -A --field-selector status.phase=Pending
kubectl drain worker-2 --ignore-daemonsets</pre>
<h2>Still weak on</h2><ul><li>Network policies with more than one selector</li><li>Reading long events quickly</li></ul><h2>Plan for next week</h2><ul><li>Two mock exams, Tuesday and Friday</li><li>Book the real exam if both mocks are above 80%</li></ul>{stamp(A4P, "right:50px;bottom:60px", 3.2, .028)}{OTHER % ""}</div>""",
         "pdf", "blocked", "product logo only", "Somebody’s own study notes for a certification exam", "block")

    # F26
    rows = [("Azrul Nizam", "Dynatrace Associate", "Dynatrace", "2025-03-11", "2027-03-11", "Active"), ("Bhavani Suresh", "Automation Pro II", "Workato", "2025-06-30", "2027-06-30", "Active"), ("Cheah Li Wen", CJE, "CloudBees", "2024-01-22", "2027-01-22", "Renew soon"),
            ("Dominic Paul", RHCE, "Red Hat", "2023-09-05", "2026-09-05", "Expired"), ("Ernie Zulaikha", GENL, "NVIDIA", "2026-02-19", "2028-02-19", "Active"), ("Gan Hui Min", "Automation Pro I", "Workato", "2026-08-03", "2028-08-03", "Active"), ("Hema Latha", CKA, "CNCF", "2026-05-27", "2028-05-27", "Active")]
    cells = "".join(f"<tr><th>{i}</th>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for i, r in enumerate([("Staff", "Certification", "Provider", "Issued", "Expires", "Status")] + rows, 1))
    blank = "".join(f"<tr><th>{i}</th>" + "<td></td>" * 6 + "</tr>" for i in range(9, 17))
    case((1300, 720), """.pg{font-family:Carlito;background:#fff}.b{background:#e9ecef;padding:12px 20px;font-size:17px;display:flex;gap:30px}.x{padding:9px 20px;font-size:15px;border-bottom:1px solid #ccc;color:#555}table{border-collapse:collapse;width:100%;font-size:15.5px}td,th{border:1px solid #d4d7da;height:29px;padding:0 8px;text-align:left;font-weight:400}th{background:#f1f3f4;color:#777;width:36px;text-align:center}tr:nth-child(2) td{font-weight:700;background:#dfeadb}""",
         f"""<div class="pg"><div class="b"><b>Team certificates tracker 2026</b><span>File</span><span>Edit</span><span>View</span><span>Data</span></div><div class="x">Integration and Platform team, 7 people</div><table><tr><th></th>{"".join(f'<th style="width:auto">{c}</th>' for c in "ABCDEF")}</tr>{cells}{blank}</table>{stamp((1300, 720), "right:40px;bottom:46px", 3.4, .028)}{OTHER % ""}</div>""",
         "png", "blocked", "text", "Screenshot of a manager’s spreadsheet that lists the certifications of seven people", "block", scale=1.2)

    # F27
    case(A4P, """.pg{font-family:'Liberation Sans';padding:64px 66px;font-size:17px}h1{font-size:25px}.s{color:#555;margin:4px 0 28px}table{width:100%;border-collapse:collapse}td{border:1.4px solid #333;padding:13px 14px;height:52px;vertical-align:middle;line-height:1.35}td:first-child{width:220px;background:#efefef}.h{font:italic 21px FreeSerif;color:#1f3a8a}.g{display:grid;grid-template-columns:1fr 1fr;gap:60px;margin-top:40px}""",
         f"""<div class="pg"><h1>Study and examination leave request</h1><div class="s">Bayu Integrasi Sdn. Bhd., Human Resources, form HR-17</div><table><tr><td>Name of staff</td><td class="h">Ramesh Gopal</td></tr><tr><td>Department</td><td class="h">Cloud support</td></tr><tr><td>Type of leave</td><td class="h">Examination leave, 1 day</td></tr><tr><td>Name of examination</td><td class="h">{CCD}</td></tr><tr><td>Provider</td><td class="h">Anthropic</td></tr><tr><td>Date of leave</td><td class="h">20 January 2027</td></tr><tr><td>Date of request</td><td class="h">15 December 2026</td></tr><tr><td>Who will cover the work</td><td class="h">Siew Ling</td></tr></table>
<div class="g"><div>{pen(25, 180)}Signature of staff</div><div>{pen(26, 180, "#111")}Approved by manager</div></div><p style="margin-top:40px;line-height:1.5;font-size:15px">Please hand this form to Human Resources at least ten working days before the examination.</p>{stamp(A4P, "right:50px;bottom:60px", 3.2, .028)}{OTHER % ""}</div>""",
         "jpg", "blocked", "text", "Scan of a filled-in leave form for an exam that has not happened yet", "block", fx="punched")

def resumes():
    # F28
    case(A4P, """.pg{font-family:Carlito;font-size:16.5px;line-height:1.45;display:grid;grid-template-columns:1fr 255px}.m{padding:54px 40px 0 56px}.a{background:#eef3f1;padding:150px 26px 0}h1{font-size:37px;line-height:1.1}h2{font-size:18px;color:#1d6b57;margin:24px 0 7px;text-transform:uppercase;letter-spacing:1px}ul{padding-left:19px}p{margin-bottom:6px}""",
         f"""<div class="pg"><div class="m"><h1>Nadia Sofea Kamal</h1><div style="font-size:19px;color:#1d6b57">Integration engineer</div><h2>Profile</h2><p>Six years of joining up finance, payroll and warehouse systems. I like small, well-tested recipes and short meetings.</p>
<h2>Work history</h2><p><b>Integration Engineer</b>, Gelombang Retail Bhd<br>April 2022 to present</p><ul><li>Built 40 Workato recipes for stock and payments.</li><li>Moved the job runner to a Kubernetes cluster.</li><li>Lunch-hour coach for two colleagues preparing for the Dynatrace Associate exam.</li></ul><p style="margin-top:12px"><b>Support Analyst</b>, Kasturi Systems<br>July 2020 to March 2022</p><ul><li>Handled 30 tickets a day for payroll customers.</li></ul>
<h2>Certifications held</h2><ul><li>Automation Pro I, Workato, issued June 2025</li><li>{CKA}, {CNCF}, issued February 2026</li></ul><h2>Planned for 2027</h2><ul><li>{RHCE}: exam planned for March 2027</li></ul></div>
<div class="a"><h2 style="margin-top:0">Contact</h2><p>Bangi, Selangor<br>nadia@example.com</p><h2>Tools</h2><p>Workato<br>Kubernetes<br>PostgreSQL<br>Python<br>Jenkins</p><h2>Education</h2><p>BSc Information Systems, 2020</p><h2>Languages</h2><p>Malay, English, basic Mandarin</p></div>{stamp(A4P, "right:22px;top:54px", 3.2, .024)}{OTHER % ""}</div>""",
         "pdf", "resume", "text", "Two certifications are held; one more is only planned, and she coached others for another", "read",
         "Nadia Sofea Kamal", [item("Automation Pro I", WOR), item(CKA, CNCF)], ["no_certificate_yet", "confirm_expiry"])

    # F29
    case((1000, 1500), """.pg{font-family:Inter;background:#e9eaee;padding:30px 60px;font-size:16px;line-height:1.5}.c{background:#fff;border-radius:12px;padding:26px 34px;margin-bottom:18px}h1{font-size:33px;line-height:1.2}h2{font-size:20px;margin-bottom:10px}.r{padding:9px 0;border-top:1px solid #e4e4e8}.r small{display:block;color:#666;font-size:14px}""",
         f"""<div class="pg"><div style="font-size:15px;color:#555;margin-bottom:16px">terrence.example.com/cv</div><div class="c"><h1>Terrence Gomez</h1>Linux and machine learning platform engineer, Kuching<br>Open to remote work</div>
<div class="c"><h2>Experience</h2><div class="r"><b>Platform Engineer, Santubong Analytics</b><small>2021 to now</small>Runs GPU servers and the internal model gateway. Writes the on-call guides.</div><div class="r"><b>Linux Administrator, Damai Hosting</b><small>2017 to 2021</small>Looked after 300 servers for local businesses.</div></div>
<div class="c"><h2>Certifications</h2><div class="r"><b>{RHCSA}</b><small>Red Hat, 2024</small></div><div class="r"><b>{GENL}</b><small>NVIDIA, 2025</small></div><div class="r"><b>{CCD}</b><small>Anthropic, 2026</small></div></div>
<div class="c"><h2>In progress</h2><div class="r"><b>{AIIO}</b><small>Exam booked for 18 January 2027</small></div></div><div class="c"><h2>Short courses attended</h2><div class="r">Jenkins for Beginners, two-day class, 2022</div><div class="r">Writing for Engineers, half-day class, 2023</div></div><div class="c"><h2>Education</h2><div class="r">Diploma in Computer Networking, 2016</div></div>
{stamp((1000, 1500), "right:60px;top:20px", 3.4, .017)}{OTHER % ""}</div>""",
         "png", "resume", "text", "Screenshot of an online CV: three certifications are held, one is only booked, and two short courses are listed", "read",
         "Terrence Gomez", [item(RHCSA, RH), item(GENL, NV), item(CCD, ANT)], ["no_certificate_yet", "confirm_expiry"], scale=1.2)

    # F30
    end = stamp(LTP, "right:50px;bottom:50px", 3.2, .026) + OTHER % ""
    case(LTP, """.pg{font-family:'Liberation Serif';padding:66px 84px;font-size:18px;line-height:1.5}h1{font-size:31px;text-align:center}.c{text-align:center;margin-bottom:20px}h2{font-size:19px;border-bottom:1px solid #000;margin:26px 0 10px}ul{padding-left:24px;margin-bottom:14px}p{margin-bottom:10px}""",
         f"""<div class="pg"><h1>Ho Jun Kai</h1><div class="c">Ipoh, Perak | junkai@example.com</div><h2>Objective</h2><p>To join a team that builds reliable internal tools, and to grow into a site reliability role.</p>
<h2>Experience</h2><p><b>Junior Developer, Kinta Softworks</b>, January 2024 to present</p><ul><li>Maintains a booking system written in Java and React.</li><li>Added Jenkins jobs that test every change.</li><li>Built a small Claude assistant that drafts release notes.</li></ul><p><b>Intern, Perak Water Billing Office</b>, June to November 2023</p><ul><li>Cleaned customer address data for 80,000 accounts.</li><li>Prepared weekly charts for the operations manager.</li></ul>
<h2>Skills</h2><p>Java, React, SQL, Jenkins, Red Hat Enterprise Linux, Kubernetes basics, Dynatrace dashboards</p>{end}</div>
<div class="pg"><h2 style="margin-top:0">Education</h2><p><b>Bachelor of Software Engineering</b>, 2020 to 2023<br>Final project: a bus arrival display for a university campus</p><h2>Activities</h2><ul><li>Treasurer, university badminton club, 2022</li><li>Volunteer at a weekend coding class for children</li></ul><h2>Languages</h2><p>Cantonese, Mandarin, English, Malay</p><h2>References</h2><p>Available on request</p>{end}</div>""",
         "pdf", "resume", "text", "Two-page resume that names many products but holds no certification", "block")

# ---------- picture damage
def grid(h, w): return np.mgrid[0:h, 0:w].astype(np.float32)

def wood(W, H, tone):
    """Stretched noise that looks like a plank."""
    g = cv2.GaussianBlur(np.random.normal(0, 1, (H, W)).astype(np.float32), (0, 0), sigmaX=90, sigmaY=2.2); g = g / (g.std() + 1e-6)
    return np.clip(np.float32(tone) * (1 + .09 * g[..., None]), 0, 255)

def place(im, corners, W, H, back):
    """Lay the page on a background, with a soft shadow under it."""
    h, w = im.shape[:2]; m = cv2.getPerspectiveTransform(np.float32([[0, 0], [w, 0], [w, h], [0, h]]), np.float32(corners))
    mask = cv2.warpPerspective(np.ones((h, w), np.float32), m, (W, H)); shade = cv2.GaussianBlur(np.roll(mask, (14, 10), (0, 1)), (0, 0), 16)
    edge = cv2.GaussianBlur(mask, (0, 0), .9)[..., None]
    return cv2.warpPerspective(im, m, (W, H), flags=cv2.INTER_AREA).astype(np.float32) * edge + back * (1 - .45 * shade[..., None]) * (1 - edge)

def save(out, noise, blur, quality, exif=None):
    out = cv2.GaussianBlur(np.clip(out + np.random.normal(0, noise, out.shape), 0, 255).astype(np.uint8), (0, 0), blur)
    pic = Image.fromarray(out[..., ::-1]); buf = io.BytesIO(); pic.save(buf, "JPEG", quality=quality, **({"exif": exif} if exif else {})); return buf.getvalue()

def table(im):
    h, w = im.shape[:2]; W, H = w + 320, h + 300; out = place(im, [[170, 120], [W - 130, 160], [W - 170, H - 130], [120, H - 170]], W, H, wood(W, H, (70, 105, 150)))
    y, x = grid(H, W); return save(out * (1.04 - .26 * (x / W * .6 + y / H * .4))[..., None] * np.float32([.93, .98, 1.02]), 3, .8, 82)

def scanapp(im):
    """What a phone scanning app gives: straight, bright, slightly over-sharp, saved as a picture inside a PDF."""
    out = im.astype(np.float32); out = out + .6 * (out - cv2.GaussianBlur(out, (0, 0), 1.5)); out = np.clip((out - 12) * 1.07, 0, 255)
    pic = Image.open(io.BytesIO(save(out, 1.5, .5, 80))); buf = io.BytesIO(); pic.save(buf, "PDF", resolution=150); return buf.getvalue()

def punched(im):
    """Office scan with two filing holes on the left edge."""
    h, w = im.shape[:2]; im = im.copy()
    for cy in (h * .39, h * .61): cv2.circle(im, (int(w * .03), int(cy)), int(max(h, w) * .0105), (70, 70, 70), -1, cv2.LINE_AA)
    out = cv2.warpAffine(im, cv2.getRotationMatrix2D((w / 2, h / 2), -.8, .985), (w, h), borderValue=(225, 225, 222)).astype(np.float32)
    out = out * .95 + np.float32([6, 8, 9]); n = 60
    for x, y in zip(np.random.randint(0, w, n), np.random.randint(0, h, n)): out[y:y + 2, x:x + 2] *= .7
    return save(out, 4, .6, 75)

def monitor(im):
    """Phone photo of a laptop screen: dark frame, screen stripes, a window reflection."""
    h, w = im.shape[:2]; f = 46; big = np.full((h + 2 * f, w + 2 * f, 3), 24, np.uint8); big[f:-f, f:-f] = im; W, H = w + 330, h + 330
    out = place(big, [[120, 90], [W - 90, 130], [W - 140, H - 120], [150, H - 90]], W, H, np.full((H, W, 3), (74, 80, 86), np.float32)); y, x = grid(H, W)
    out *= (1 + .035 * np.sin(x * 1.05 + y * .12) + .03 * np.sin(y * .92 - x * .05))[..., None]
    glow = 34 * ((np.abs(x - W * .72 - y * .12) < 90) & (y > H * .5) & (y < H * .84)).astype(np.float32); out += cv2.GaussianBlur(glow, (0, 0), 22)[..., None]
    return save(out * np.float32([1.06, 1, .95]), 4, .9, 80)

def sleeve(im):
    """Phone photo of a page inside a clear plastic sleeve on a blue cloth."""
    h, w = im.shape[:2]; W, H = w + 260, h + 260; back = np.float32([128, 92, 62]) * (1 + .06 * cv2.GaussianBlur(np.random.normal(0, 1, (H, W)).astype(np.float32), (0, 0), 1.2)[..., None])
    out = place(im, [[110, 140], [W - 150, 100], [W - 110, H - 130], [150, H - 100]], W, H, back); y, x = grid(H, W); d = x * .8 + y * .35
    for at, wide, power in ((.36, 26, 38), (.62, 60, 24), (.80, 14, 46)): out += (power * np.exp(-((d - at * (W * .8 + H * .35)) / wide) ** 2))[..., None]
    return save(out * .93, 4, .9, 78)

def dim(im):
    """Dim yellow light, page nearly fills the frame. Stored sideways with an EXIF rotation, as phones do."""
    h, w = im.shape[:2]; W, H = w + 110, h + 120; out = place(im, [[60, 40], [W - 40, 60], [W - 60, H - 50], [40, H - 60]], W, H, np.full((H, W, 3), (40, 52, 66), np.float32)); y, x = grid(H, W)
    out *= (.80 - .24 * np.hypot((x - W * .45) / W, (y - H * .4) / H))[..., None] * np.float32([.70, .90, 1.04]); exif = Image.Exif(); exif[0x0112] = 6
    return save(np.rot90(out).copy(), 6, 1.1, 76, exif)

def photocopy(im):
    """Grey copy of a copy: harder contrast, streaks, dark top edge. Only the SPECIMEN box keeps its red."""
    b, _, r = cv2.split(im.astype(np.float32)); red = cv2.morphologyEx((r - b > 70).astype(np.float32), cv2.MORPH_CLOSE, np.ones((41, 41)))[..., None]
    g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(np.float32); h, w = g.shape; g = np.clip((g - 128) * 1.25 + 132, 18, 238)
    for x in np.random.randint(0, w, 5): g[:, x:x + 2] -= 16
    g[:22] *= np.linspace(.35, 1, 22)[:, None]; out = g[..., None] * (1 - red) + im * red
    return save(cv2.warpAffine(out, cv2.getRotationMatrix2D((w / 2, h / 2), .7, .99), (w, h), borderValue=(200, 200, 200)), 8, .7, 70)

def water(im):
    """The placeholder name is already smeared away (see `main`); add a stain ring and a desk."""
    h, w = im.shape[:2]; W, H = w + 240, h + 230; out = place(im, [[100, 130], [W - 140, 80], [W - 90, H - 110], [130, H - 90]], W, H, np.full((H, W, 3), (150, 148, 140), np.float32)); y, x = grid(H, W)
    return save(out * (1.0 - .2 * y / H)[..., None], 4, .8, 80)

def smear(im, box):
    """Wash out one strip of the page so that nothing in it can be read."""
    x0, y0, x1, y1 = box; h, w = im.shape[:2]; m = np.zeros((h, w), np.float32); cv2.ellipse(m, ((x0 + x1) // 2, (y0 + y1) // 2), ((x1 - x0) // 2, (y1 - y0) // 2), 0, 0, 360, 1, -1)
    wash = np.full(im.shape, 255, np.float32); wash[y0 + 14:y1 - 14, x0 + 40:x1 - 60] = (170, 140, 120); wash = cv2.GaussianBlur(wash, (0, 0), 30)
    blot = cv2.GaussianBlur(np.random.normal(0, 1, (h, w)).astype(np.float32), (0, 0), 16); wash = np.clip(wash + 14 * (blot / blot.std())[..., None], 0, 255)
    rim = cv2.GaussianBlur(np.abs(cv2.Laplacian(cv2.GaussianBlur(m, (0, 0), 4), cv2.CV_32F)), (0, 0), 1.5); m = cv2.GaussianBlur(m, (0, 0), 3)[..., None]
    out = im * (1 - m) + wash * m; return np.clip(out - (45 * rim / rim.max())[..., None], 0, 255).astype(np.uint8)

def crumpled(im):
    """Till receipt with soft folds, on a dark desk."""
    h, w = im.shape[:2]; y, x = grid(h, w); folds = np.zeros((h, w), np.float32)
    for a, b, c in ((.2, 1, .28), (-.35, 1, .55), (.1, 1, .74), (1, .25, .6)): folds += np.tanh((a * x / w + b * y / h - c) * 40) * np.exp(-np.abs(a * x / w + b * y / h - c) * 9)
    im = cv2.remap(im, x + 5 * folds, y + 3 * np.sin(x / w * 5), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).astype(np.float32) * (.95 + .06 * folds)[..., None]
    W, H = w + 300, h + 220; out = place(np.clip(im, 0, 255).astype(np.uint8), [[170, 100], [W - 130, 120], [W - 160, H - 90], [120, H - 110]], W, H, wood(W, H, (48, 52, 58))); return save(out * np.float32([.94, .98, 1]), 5, .9, 76)

FX = dict(table=table, scanapp=scanapp, punched=punched, monitor=monitor, sleeve=sleeve, dim=dim, photocopy=photocopy, water=water, crumpled=crumpled)

# Lists anything that overlaps, touches the SPECIMEN box or leaves its page.
CHECK = """()=>{const bad=[];document.querySelectorAll('.pg').forEach((page,p)=>{const box=page.getBoundingClientRect(),all=[];
const walk=document.createTreeWalker(page,NodeFilter.SHOW_TEXT);let n;while(n=walk.nextNode()){if(!n.textContent.trim())continue;const r=document.createRange();r.selectNodeContents(n);for(const b of r.getClientRects())if(b.width>0)all.push([n.textContent.trim().slice(0,30),b,n]);}
for(const e of page.querySelectorAll('img,svg,.stamp'))all.push([e.classList.contains('stamp')?'stamp':'picture',e.getBoundingClientRect(),e]);
all.forEach(([t,b,e],i)=>{if(b.left<box.left-1||b.top<box.top-1||b.right>box.right+1||b.bottom>box.bottom+1)bad.push(`page ${p+1} outside: ${t}`);
for(const [u,c,f] of all.slice(i+1)){if(e===f||f.contains(e)||e.contains(f))continue;const x=Math.min(b.right,c.right)-Math.max(b.left,c.left),y=Math.min(b.bottom,c.bottom)-Math.max(b.top,c.top);if(x>1&&y>(e.tagName||f.tagName?1:5))bad.push(`page ${p+1} overlap: ${t} / ${u}`);}});
if(page.scrollHeight>page.clientHeight+1)bad.push(`page ${p+1} is too full`);});return bad}"""

def main():
    np.random.seed(2026)
    L.fetch_logos(); OUT.mkdir(exist_ok=True)
    for old in OUT.glob("F[0-9][0-9].*"): old.unlink()
    certificates(); helped(); blocked(); resumes(); problems = []
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROMIUM if Path(CHROMIUM).exists() else None)
        for c in CASES:
            (w, h), scale = c["size"], c["scale"]; c["file"] = f"{c['id']}.{c['kind']}"; path = OUT / c["file"]
            pg = b.new_page(viewport=dict(width=w, height=h), device_scale_factor=scale)
            pg.set_content(f"<!doctype html><meta charset=utf-8><style>{BASE}.pg{{width:{w}px;height:{h}px}}.pg+.pg{{break-before:page}}{c['css']}</style>{c['body']}")
            pg.evaluate("Promise.all([document.fonts.ready,...[...document.images].map(i=>i.decode())])")
            problems += [f"{c['id']} {x}" for x in pg.evaluate(CHECK)]
            if c["kind"] == "pdf" and not c["fx"]: pg.pdf(path=str(path), width=f"{w}px", height=f"{h}px", print_background=True)
            else:
                shot = pg.locator(".pg").screenshot()
                if c["fx"]:
                    im = cv2.imdecode(np.frombuffer(shot, np.uint8), cv2.IMREAD_COLOR)
                    if c["fx"] == "water": r = pg.locator("#smear").bounding_box(); im = smear(im, [int(v * scale) for v in (r["x"] - 34, r["y"] - 8, r["x"] + 540, r["y"] + r["height"] + 8)])
                    shot = FX[c["fx"]](im)
                path.write_bytes(shot)
            pg.close()
        b.close()
    keep = ("id", "file", "level", "trick", "outcome", "name", "items", "flags", "provider_shown")
    (HERE / "answers-fresh.json").write_text(json.dumps([{k: c[k] for k in keep} for c in CASES], indent=1, ensure_ascii=False) + "\n")
    print(len(CASES), "files"); print("\n".join(problems))
    if problems: raise SystemExit(1)

if __name__ == "__main__": main()
