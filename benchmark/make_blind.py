"""Builds the blind test set: samples-blind/B01..B16 and answers-blind.json.

Written without looking at the reader or its results, so wording and layout are
independent of how it was tuned. Every person, ID and signatory is invented, no
provider logo or artwork is used, and every page says it is a test specimen.
Run: python make_blind.py
"""
import json, os
from pathlib import Path

import cv2
import numpy as np
from playwright.sync_api import sync_playwright

from make_samples import to_cv

HERE = Path(__file__).parent
OUT = HERE / "samples-blind"
CHROMIUM = os.environ.get("CHROMIUM", "/opt/pw-browsers/chromium")

DYN, WOR, CLB, RH, NV, ANT = "Dynatrace", "Workato", "CloudBees", "Red Hat", "NVIDIA", "Anthropic"
RHS = "Red Hat Certified Specialist in Developing Automation with Ansible Automation Platform"
RHCE = "Red Hat Certified Engineer"
AIIO = "NVIDIA-Certified Associate: AI Infrastructure and Operations"
GENL = "NVIDIA-Certified Associate: Generative AI LLMs"
AII = "NVIDIA-Certified Professional: AI Infrastructure"
CCA = "Claude Certified Architect – Foundations"

BASE = """*{box-sizing:border-box;margin:0}body{color:#222}
.pg{position:relative;overflow:hidden;background:#fff;break-after:page}.pg:last-child{break-after:auto}
.spec{position:absolute;left:0;right:0;bottom:9px;text-align:center;font:10.5px 'Liberation Sans';color:#6d6d6d}
.sig{font-family:FreeSerif;font-style:italic}"""

def cert_note(provider): return f'<div class="spec">TEST SPECIMEN with an invented person. Not a real certificate and not issued by {provider}.</div>'
DOC_NOTE = '<div class="spec">TEST SPECIMEN with invented details. Not a real document.</div>'

def seal(words, colour, size=130):
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 130 130"><circle cx="65" cy="65" r="61" fill="none" stroke="{colour}" stroke-width="3" stroke-dasharray="5 3"/>'
            f'<circle cx="65" cy="65" r="53" fill="none" stroke="{colour}" stroke-width="1.5"/><path id="a" d="M65 65m-41 0a41 41 0 1 1 82 0a41 41 0 1 1 -82 0" fill="none"/>'
            f'<text font-family="Liberation Sans" font-size="11" fill="{colour}"><textPath href="#a" textLength="252" lengthAdjust="spacingAndGlyphs">{words}</textPath></text>'
            f'<path d="M65 43l6.5 14 15.5 2-11.300 10.700 2.800 15.300-13.500-7.500-13.500 7.500 2.800-15.300-11.300-10.700 15.500-2z" fill="{colour}"/></svg>')

def item(cert, prov, issued=None, expires=None, cid=None):
    return dict(certification=cert, provider=prov, issued=issued, expires=expires, credential_id=cid)

CASES = []
def case(size, css, body, kind, level, trick, outcome, name=None, items=(), flags=(), fx=None):
    CASES.append(dict(id=f"B{len(CASES)+1:02d}", size=size, css=css, body=body, kind=kind, level=level, trick=trick,
                      outcome=outcome, name=name, items=list(items), flags=list(flags), fx=fx))

# ---------- certificates that should be read
case((1123, 794), """.pg{font-family:Caladea;padding:34px}.fr{border:2px solid #7d6b3c;outline:7px solid #efe8d3;height:712px;padding:62px 100px;text-align:center}
h1{font-size:30px;font-weight:400;letter-spacing:7px}.tx{font-size:25px;line-height:1.75;margin-top:44px}.tx b{font-size:29px}
.sg{display:flex;justify-content:space-between;margin-top:46px;font-size:15px}.sg i{font-size:25px}.no{margin-top:26px;font-size:13px;color:#555}""",
     f"""<div class="pg"><div class="fr"><h1>LETTER OF CERTIFICATION</h1>
<p class="tx">Let it be known that <b>Benedict Ooi Chin Huat</b>, having met every requirement set by the examining panel, is hereby recognised by Dynatrace as a <b>Dynatrace Professional</b>, with effect from the 7th day of March 2026. This recognition lapses on the 7th day of March 2028 unless it is renewed beforehand.</p>
<div class="sg"><div><i class="sig">Ingrid Falkenrath</i><br>Chair, Examining Panel</div><div><i class="sig">Tobias Wernick</i><br>Registrar</div></div>
<p class="no">Entered in the register under no. DP/2026/073914</p></div>{cert_note(DYN)}</div>""",
     "pdf", "hard", "Everything is in one flowing sentence, with no labels; dates written as “the 7th day of March 2026”; two signatories", "read",
     "Benedict Ooi Chin Huat", [item("Dynatrace Professional", DYN, "2026-03-07", "2028-03-07", "DP/2026/073914")])

case((1280, 860), """.pg{font-family:Carlito;background:#f6f7f9}.bar{height:46px;background:#dfe2e7;display:flex;align-items:center;gap:9px;padding:0 16px}.bar i{width:12px;height:12px;border-radius:6px;background:#aab0b9}
.url{background:#fff;border-radius:13px;flex:1;margin-left:18px;padding:4px 16px;font-size:14px;color:#555}.nav{background:#fff;border-bottom:1px solid #dcdfe4;padding:15px 60px;font-size:16px;color:#3c4654;display:flex;gap:34px}.nav b{margin-right:auto}
.m{display:grid;grid-template-columns:290px 1fr 250px;gap:44px;padding:44px 60px}.bd{background:#fff;border:1px solid #dcdfe4;height:290px;display:flex;align-items:center;justify-content:center}
h1{font-size:36px}.by{font-size:18px;color:#596273;margin:4px 0 22px}.er{font-size:22px;margin-bottom:22px}.d{font-size:16px;line-height:1.5}.tg span{display:inline-block;background:#e4e9f1;border-radius:4px;padding:3px 10px;margin:12px 6px 0 0;font-size:14px}
.r{font-size:16px}.r small{display:block;color:#7a8290;font-size:13px;margin-top:16px}.nx{margin:0 60px;border-top:1px solid #dcdfe4;padding-top:20px;font-size:16px}""",
     f"""<div class="pg"><div class="bar"><i></i><i></i><i></i><div class="url">badges.example.com/public/9c41e07ab2d84f6f</div></div>
<div class="nav"><b>Badge wallet</b><span>Explore</span><span>Organisations</span><span>Sign in</span></div>
<div class="m"><div class="bd">{seal("VERIFIED ACHIEVEMENT &#8226; 2026 &#8226; LEVEL TWO &#8226;", "#2c6e8f", 200)}</div>
<div><h1>Automation Pro II</h1><div class="by">Issued by Workato</div><div class="er">Earned by <b>Norazlina Zulkifli</b></div>
<p class="d">Earners of this badge design multi-step recipes, handle errors gracefully and manage reusable connections across workspaces.</p><div class="tg"><span>Integration</span><span>Error handling</span><span>APIs</span></div></div>
<div class="r"><small>Date issued</small>Apr 8, 2026<small>Expires</small>Apr 8, 2028<small>Credential ID</small>9c41e07ab2d84f6f<small>Type</small>Certification</div></div>
<div class="nx"><b>You might like next:</b> Automation Pro III &nbsp;&#183;&nbsp; 312 people viewed this badge this month</div>{cert_note(WOR)}</div>""",
     "png", "hard", "Browser screenshot of a badge page; another certification is advertised as the next step", "read",
     "Norazlina Zulkifli", [item("Automation Pro II", WOR, "2026-04-08", "2028-04-08", "9c41e07ab2d84f6f")])

case((794, 1123), """.pg{font-family:'Liberation Sans';padding:80px 74px}h1{font-size:27px;color:#17324d}.sb{font-size:15px;color:#555;margin:8px 0 44px}
table{width:100%;border-collapse:collapse;font-size:17px}td{border:1px solid #9aa7b4;padding:15px 16px;vertical-align:top}td:first-child{width:220px;background:#eef2f6;font-weight:700}
.st{font-size:14px;line-height:1.6;margin-top:36px}.sg{margin-top:56px;font-size:15px}.sg i{font-size:26px}.sl{position:absolute;right:80px;bottom:120px}""",
     f"""<div class="pg"><h1>Statement of Professional Certification</h1><div class="sb">This statement may be shown to employers as evidence of the qualification below.</div>
<table><tr><td>Candidate</td><td>LIYANA FARHANA BINTI SULAIMAN</td></tr><tr><td>Qualification</td><td>Certified Jenkins Engineer</td></tr><tr><td>Awarding body</td><td>CloudBees</td></tr>
<tr><td>Examination sat</td><td>23/02/2026</td></tr><tr><td>Date of award</td><td>27/02/2026</td></tr><tr><td>Date of expiry</td><td>27/02/2029</td></tr><tr><td>Licence number</td><td>CJE-58213-K</td></tr></table>
<p class="st">The candidate demonstrated competence in pipeline design, agent management and controller administration under supervised conditions.</p>
<div class="sg"><i class="sig">Marguerite Dolan</i><br>Marguerite Dolan<br>Director of Assessment</div><div class="sl">{seal("CERTIFICATION OFFICE &#8226; SEALED COPY &#8226;", "#8b2f2f")}</div>{cert_note(CLB)}</div>""",
     "pdf", "plain", "Portrait page with all details in a table; name in capitals; the exam date is close to the award date; day-first dates that can only be read one way", "read",
     "LIYANA FARHANA BINTI SULAIMAN", [item("Certified Jenkins Engineer", CLB, "2026-02-27", "2029-02-27", "CJE-58213-K")])

case((900, 1200), """.pg{font-family:FreeSerif;padding:76px 70px;background:#fffdf8;border:12px solid #efe9dd}.a{font-size:22px}h1{font-size:33px;line-height:1.28;margin:16px 0 44px}.nm{font-size:37px;border-bottom:2px solid #444;padding-bottom:12px;margin:14px 0 34px}
.t{font-size:19px;line-height:1.55}.g{display:grid;grid-template-columns:230px 1fr;row-gap:16px;font-size:20px;margin-top:44px}.g span:nth-child(odd){color:#666}.sg{position:absolute;left:70px;bottom:90px;font-size:17px}.sg i{font-size:32px}""",
     f"""<div class="pg"><div class="a">Red Hat is pleased to confer the title of</div><h1>{RHS}</h1>
<div class="a">upon</div><div class="nm">Muhammad Syafiq Aiman bin Abdul Rahman</div>
<p class="t">who completed the hands-on performance examination in full and to the required standard.</p>
<div class="g"><span>Certification ID</span><span>241-906-377</span><span>Valid from</span><span>December 1, 2024</span><span>Valid to</span><span>December 1, 2027</span></div>
<div class="sg"><i class="sig">Callum Prentiss</i><br>Vice President, Learning Services</div>{cert_note(RH)}</div>""",
     "jpg", "hard", "Phone photo of a printed page on a desk; title comes before the name; long name with “bin”; issue date is called “Valid from”", "read",
     "Muhammad Syafiq Aiman bin Abdul Rahman", [item(RHS, RH, "2024-12-01", "2027-12-01", "241-906-377")], fx="desk")

case((1056, 816), """.pg{font-family:'DejaVu Serif';text-align:center;padding:66px 80px;border:22px solid #f0eeee}.k{font-size:14px;letter-spacing:4px;color:#8a1c1c}h1{font-size:39px;margin:16px 0 34px;font-weight:400}
.b{font-size:16px}.nm{font-size:30px;margin:18px 0}.l{font-size:15px;line-height:1.7;margin:0 90px}.sg{display:grid;grid-template-columns:1fr 1fr 1fr;margin-top:46px;align-items:end;font-size:12.5px;line-height:1.5}.sg i{font-size:22px}
.ft{position:absolute;left:60px;right:60px;bottom:36px;border-top:1px solid #bbb;padding-top:10px;display:flex;justify-content:space-between;font-size:12.5px}""",
     f"""<div class="pg"><div class="k">RED HAT CERTIFICATION PROGRAM</div><h1>{RHCE}</h1><div class="b">Presented to</div><div class="nm">Harvinder Kaur a/p Baldev Singh</div>
<p class="l">in recognition of the skills, knowledge and persistence shown in passing the practical examination for this certification</p>
<div class="sg"><div><i class="sig">Rosalind Achterberg</i><br>Rosalind Achterberg<br>Chief People Officer</div><div>{seal("OFFICIAL SEAL &#8226; EXAMINATION PASSED &#8226;", "#8a1c1c", 120)}</div><div><i class="sig">Desmond Kilbride</i><br>Desmond Kilbride<br>Director, Certification</div></div>
<div class="ft"><span>Awarded November 18, 2025</span><span>Certificate 190-254-866</span></div>{cert_note(RH)}</div>""",
     "pdf", "hard", "No expiry date anywhere; two signatories printed twice each; date and number only in the footer", "read",
     "Harvinder Kaur a/p Baldev Singh", [item(RHCE, RH, "2025-11-18", None, "190-254-866")], ["confirm_expiry"])

case((1123, 794), """.pg{font-family:Carlito;display:grid;grid-template-columns:1fr 330px}.l{padding:80px 60px}.l .o{font-size:17px;letter-spacing:2px;color:#4f7a12}.nm{font-size:42px;font-weight:700;line-height:1.15;margin:64px 0 16px}.t{font-size:20px;line-height:1.5}.t b{display:block;font-size:29px;line-height:1.25;margin:14px 0;color:#33500a}
.spec{grid-column:1/-1}.r{background:#eef3e4;padding:80px 38px 0;font-size:20px}.r small{display:block;font-size:13px;letter-spacing:1px;text-transform:uppercase;color:#66734f;margin-bottom:3px}.r div{margin-bottom:28px}.u{font-size:14px;word-break:break-all}.w{position:absolute;left:60px;bottom:60px;font-size:15px}.w i{font-size:25px}""",
     f"""<div class="pg"><div class="l"><div class="o">NVIDIA CERTIFICATION</div><div class="nm">Dayang Nurfatihah binti Awang Tengah</div>
<div class="t">has passed the proctored assessment and now holds the title<b>{AIIO}</b></div><div class="w"><i class="sig">Leopold Varga</i><br>Leopold Varga, Global Head of Training</div></div>
<div class="r"><div><small>Credential no.</small>4480-1937-QX</div><div><small>Issue date</small>2026/08/19</div><div><small>Expiry date</small>2028/08/19</div><div><small>Delivery</small>Online, proctored</div><div class="u"><small>Check this credential</small>https://verify.example.com/c/4480-1937-QX</div></div>{cert_note(NV)}</div>""",
     "pdf", "plain", "Two columns; labels sit above their values; year-first dates with slashes; verification link repeats the ID", "read",
     "Dayang Nurfatihah binti Awang Tengah", [item(AIIO, NV, "2026-08-19", "2028-08-19", "4480-1937-QX")])

case((1100, 850), """.pg{font-family:'Liberation Serif';padding:58px 90px;text-align:center}.o{font-size:24px;letter-spacing:5px}h1{font-size:47px;font-weight:700;margin:28px 0 2px}h2{font-size:34px;font-weight:400}.t{font-size:20px;margin:26px 0 8px}.nm{font-size:41px;letter-spacing:1px}
.x{font-size:18px;margin-top:20px;line-height:1.5}.dt{display:flex;justify-content:center;gap:60px;margin-top:32px;font-size:19px;font-weight:700}.b{position:absolute;left:90px;right:90px;bottom:62px;display:flex;justify-content:space-between;align-items:end;font-size:16px;text-align:left}.b i{font-size:28px}""",
     f"""<div class="pg"><div class="o">NVIDIA</div><h1>NVIDIA-Certified Professional</h1><h2>AI Infrastructure</h2><div class="t">Congratulations to</div><div class="nm">Yeoh Sze Ling</div>
<div class="x">for deploying, tuning and troubleshooting accelerated computing clusters<br>at a professional level</div><div class="dt"><span>ACHIEVED 19 AUG 2025</span><span>VALID THROUGH 19 AUG 2027</span></div>
<div class="b"><div><i class="sig">Anneliese Thorburn</i><br>Senior Director, Developer Programs</div><div>{seal("PROFESSIONAL LEVEL &#8226; AUTHENTIC COPY &#8226;", "#4d7a0c", 125)}</div><div>Serial<br>AII.P.0029561</div></div>{cert_note(NV)}</div>""",
     "jpg", "hard", "Grey, slightly crooked office scan; the certification name is split over two lines of different size, with no colon", "read",
     "Yeoh Sze Ling", [item(AII, NV, "2025-08-19", "2027-08-19", "AII.P.0029561")], fx="scan")

case((1123, 794), """.pg{font-family:'DejaVu Sans';background:#fbfbfe}.h{background:#2b2f57;color:#fff;padding:36px 80px;font-size:23px;display:flex;justify-content:space-between}.b{padding:58px 80px}.nm{font-size:39px;font-weight:700}.t{font-size:18px;margin:12px 0 30px}h1{font-size:34px;font-weight:400;color:#2b2f57}
.f{position:absolute;left:80px;right:80px;bottom:76px;display:grid;grid-template-columns:1fr 1fr 1fr;font-size:16px}.f b{display:block;font-size:19px;margin-top:5px}.p{font-size:15px;line-height:1.65;margin-top:32px;width:760px;color:#444}""",
     f"""<div class="pg"><div class="h"><span>Dynatrace</span><span>Certified</span></div><div class="b"><div class="nm">Kugan Selvaratnam</div><div class="t">met the pass mark and is entitled to use the designation</div><h1>Dynatrace Associate</h1>
<p class="p">Holders understand the platform's architecture, can navigate dashboards and problems, and can explain how agents are deployed.</p></div>
<div class="f"><div>Issue date<b>05/11/2025</b></div><div>Valid until<b>05/11/2027</b></div><div>Test centre<b>Penang 07</b></div></div>{cert_note(DYN)}</div>""",
     "pdf", "hard", "05/11/2025 could be 5 November or May 11, so it must be flagged; no ID, but a test centre number sits where one might be", "read",
     "Kugan Selvaratnam", [item("Dynatrace Associate", DYN)], ["ambiguous_date"])

case((1056, 816), """.pg{font-family:'Liberation Serif';background:#fdfaf5;padding:96px 110px}.q{font-size:28px;line-height:1.6}.q b{font-weight:700}.s{margin-top:60px;font-size:17px;line-height:1.4}.s i{font-size:32px}
.f{position:absolute;left:110px;right:110px;bottom:62px;border-top:1px solid #b9a98e;padding-top:14px;font:14px/1.7 'Liberation Sans';color:#4b453b}""",
     f"""<div class="pg"><p class="q">We are delighted to confirm that <b>THARSHINI A/P KUMARAVEL</b> has earned the <b>{CCA}</b> credential from Anthropic, after showing sound judgement in designing, evaluating and running applications built on Claude.</p>
<div class="s"><i class="sig">Oriana Castellanos</i><br>Oriana Castellanos<br>Certification Lead</div>
<div class="f">Conferred 30 June 2026 &nbsp;|&nbsp; Renew by 30 June 2027 &nbsp;|&nbsp; Reference 5e0d7c1a-93b4-4f28-a6c0-7b19d2f4e835<br>Confirm at verify.example.com/anthropic</div>{cert_note(ANT)}</div>""",
     "pdf", "plain", "Letter-style sentence with a capitalised “A/P” name; the expiry is called “Renew by” in a one-line footer", "read",
     "THARSHINI A/P KUMARAVEL", [item(CCA, ANT, "2026-06-30", "2027-06-30", "5e0d7c1a-93b4-4f28-a6c0-7b19d2f4e835")])

case((430, 900), """.pg{font-family:Carlito;background:#eceff1}.st{display:flex;justify-content:space-between;padding:10px 22px;font-size:14px;font-weight:700;background:#fff}.tb{background:#fff;padding:12px 22px;font-size:18px;border-bottom:1px solid #d5dade}
.c{background:#fff;margin:16px;border-radius:12px;padding:26px 22px;text-align:center}.c .p{font-size:16px;color:#17635a}.c h1{font-size:30px;margin:10px 0}.c .n{font-size:24px;font-weight:700;margin-top:6px}.c .x{font-size:15px;color:#555;line-height:1.4}
.d{background:#fff;margin:0 16px;border-radius:12px;padding:6px 22px;font-size:16px}.d div{display:flex;justify-content:space-between;padding:12px 0;border-bottom:1px solid #edf0f2}.d div:last-child{border:0}.d span:first-child{color:#6b747b}.bt{margin:18px 16px;background:#17635a;color:#fff;border-radius:24px;text-align:center;padding:12px;font-size:17px}.spec{font-size:9.5px;padding:0 24px}""",
     f"""<div class="pg"><div class="st"><span>21:47</span><span>5G &nbsp; 63%</span></div><div class="tb">&#8249; &nbsp; My achievements</div>
<div class="c"><div class="p">Workato</div><h1>Automation Pro III</h1><div class="x">Certification awarded to</div><div class="n">Edmund Kho</div></div>
<div class="d"><div><span>Status</span><span>Active</span></div><div><span>Awarded</span><span>30 Oct 2025</span></div><div><span>Validity</span><span>2 years from award</span></div><div><span>Certificate no.</span><span>WAP3-7KQ2M9XD</span></div><div><span>Assessor</span><span>Felicity Brandvold</span></div></div>
<div class="bt">Share</div>{cert_note(WOR)}</div>""",
     "png", "hard", "Phone app screenshot with a clock and battery reading; expiry is given only as “2 years from award”; an assessor is named", "read",
     "Edmund Kho", [item("Automation Pro III", WOR, "2025-10-30", "2027-10-30", "WAP3-7KQ2M9XD")])

# ---------- a person must help
case((1123, 794), """.pg{font-family:Caladea;padding:70px 90px;border-left:70px solid #1d5c63}.o{font-size:21px}h1{font-size:40px;margin:56px 0 10px;color:#1d5c63}.t{font-size:19px;line-height:1.5}.nm{font-size:36px;margin:26px 0 8px}
.f{position:absolute;left:90px;right:90px;bottom:74px;display:flex;justify-content:space-between;align-items:end;font-size:16px;line-height:1.7}.f i{font-size:26px}""",
     f"""<div class="pg"><div class="o">Tembaga Cloud Skills Council</div><h1>Certified Service Reliability Practitioner</h1><div class="t">The council admits to this certification</div><div class="nm">Marcus Anak Jelani</div>
<div class="t">after a written paper and a four-hour practical examination.</div><div class="f"><div>Admitted: 12 May 2026<br>Expires: 12 May 2029<br>Member certificate: TCSC-R-00871</div><div><i class="sig">Philippa Wainscott</i><br>Council Secretary</div></div>{cert_note("Tembaga Cloud Skills Council")}</div>""",
     "pdf", "hard", "Complete, well-formed certificate from a provider nobody has listed before", "help",
     "Marcus Anak Jelani", [item("Certified Service Reliability Practitioner", "Tembaga Cloud Skills Council", "2026-05-12", "2029-05-12", "TCSC-R-00871")], ["new_certification"])

# ---------- must be blocked, though they look close
case((794, 1123), """.pg{font-family:Carlito;padding:66px 72px;font-size:16.5px;line-height:1.5}h1{font-size:31px;line-height:1.2}.m{color:#5a6470;margin:6px 0 22px}h2{font-size:19px;margin:24px 0 6px;color:#0f4c81}li{margin:5px 0}ul{padding-left:22px}""",
     f"""<div class="pg"><h1>Senior Automation Engineer</h1><div class="m">Meranti Digital Sdn Bhd &nbsp;&#183;&nbsp; Cyberjaya, hybrid &nbsp;&#183;&nbsp; Full time &nbsp;&#183;&nbsp; Posted 3 November 2026</div>
<p>We are growing our platform team and need someone who enjoys replacing manual work with dependable automation.</p><h2>What you will do</h2><ul><li>Own the build and release pipelines used by nine product teams</li><li>Write and review playbooks for around 600 servers</li><li>Coach two junior engineers</li></ul>
<h2>What we are looking for</h2><ul><li>Five years in a similar role</li><li>{RHCE}, or willing to earn it within six months</li><li>Certified Jenkins Engineer (CloudBees) is an advantage</li><li>{CCA}, or Dynatrace Associate, is a bonus</li></ul>
<h2>What we offer</h2><ul><li>Exam fees paid, plus five days of study leave a year</li><li>Medical cover for you and your family</li></ul><h2>How to apply</h2><p>Send your resume to Suhaila Mansor, Talent Partner, by 15 January 2027. Quote job reference MD-ENG-2214.</p>{DOC_NOTE}</div>""",
     "pdf", "blocked", "A job advert that lists four certifications as wanted, with a contact person, dates and a reference number", "block")

case((1120, 800), """.pg{font-family:'DejaVu Sans';background:#f4f4f8;padding:44px 90px}.c{background:#fff;border:1px solid #d8d8e2;border-radius:10px;padding:38px 48px;height:660px}.k{font-size:14px;color:#6a6a80}h1{font-size:26px;margin:8px 0 26px}.s{display:flex;gap:44px;align-items:center}.big{font-size:62px;font-weight:700;color:#227a45}.ps{font-size:19px}
table{width:100%;border-collapse:collapse;margin-top:26px;font-size:15.5px}td{border-top:1px solid #e3e3ea;padding:11px 0}td:last-child{text-align:right}.n{margin-top:24px;font-size:14px;color:#555;line-height:1.5}""",
     f"""<div class="pg"><div class="c"><div class="k">Practice test 3 of 5</div><h1>{CCA}</h1><div class="s"><div class="big">84%</div><div class="ps"><b>Passed</b><br>Well done, Izzati Ramli!<br>Finished 21 September 2026</div></div>
<table><tr><td>Designing applications</td><td>18 of 20</td></tr><tr><td>Prompting and evaluation</td><td>15 of 20</td></tr><tr><td>Tools and integrations</td><td>17 of 20</td></tr><tr><td>Safety and operations</td><td>17 of 20</td></tr><tr><td>Attempt ID</td><td>PT-3-660184</td></tr></table>
<p class="n">Your access to this question bank expires on 21 December 2026. Practice scores help you prepare and are not a prediction of your result in the real exam.</p></div>{DOC_NOTE}</div>""",
     "png", "blocked", "A practice-test score that says “Passed”, with a name, certification, date, ID and an expiry", "block")

case((816, 1056), """.pg{font-family:'Liberation Sans';padding:58px 66px;font-size:15.5px;line-height:1.6}.h{border-bottom:1px solid #aaa;padding-bottom:14px;margin-bottom:26px;font-size:14px}.h b{display:inline-block;width:70px}.h h1{font-size:21px;margin-bottom:12px}p{margin-bottom:15px}.v{border:2px dashed #5b57a6;padding:20px 26px;margin:22px 0;font-size:17px;line-height:1.8}.v b{font-size:22px;letter-spacing:2px}""",
     f"""<div class="pg"><div class="h"><h1>Congratulations! Your free certification voucher is here</h1><b>From:</b>Learning Rewards &lt;rewards@example.com&gt;<br><b>To:</b>Kenneth Lau Boon Keat<br><b>Date:</b>Mon, 5 Oct 2026 09:12</div>
<p>Hi Kenneth,</p><p>Thank you for joining our autumn learning challenge. You have earned one free attempt at a certification exam of your choice.</p>
<div class="v">Voucher code: <b>FALL-26-8XQT-41</b><br>Issued: 5 October 2026<br>Expires: 31 March 2027<br>Worth: one exam attempt</div>
<p>You can use it for any one of these:</p><p>&#8226; Dynatrace Professional<br>&#8226; {AIIO}<br>&#8226; {GENL}</p><p>Enter the code at checkout when you schedule your exam. It works once and cannot be exchanged for cash.</p><p>Good luck!<br>Beatrix Lindqvist<br>Learning Rewards team</p>{DOC_NOTE}</div>""",
     "pdf", "blocked", "A voucher email: “Congratulations”, “earned”, issue and expiry dates and a code, but only for a future exam", "block")

# ---------- resumes
case((794, 1123), """.pg{font-family:Caladea;padding:62px 70px;font-size:15.5px;line-height:1.5}.t{text-align:center;border-bottom:3px double #333;padding-bottom:16px}.t h1{font-size:29px;font-weight:400;letter-spacing:2px}h2{font-size:15px;letter-spacing:2px;margin:24px 0 8px}
table{width:100%;border-collapse:collapse}th,td{text-align:left;border:1px solid #aaa;padding:8px 10px;font-size:14.5px}th{background:#f0f0ec}.j{display:grid;grid-template-columns:130px 1fr;gap:6px 14px}""",
     f"""<div class="pg"><div class="t"><h1>FAIZAL IKHWAN BIN OTHMAN</h1>Johor Bahru &nbsp;|&nbsp; faizal.ikhwan@example.com &nbsp;|&nbsp; 010-000 0000</div>
<h2>SUMMARY</h2><p>Infrastructure engineer with nine years in hosting and data centres, now focused on GPU platforms.</p>
<h2>PROFESSIONAL QUALIFICATIONS</h2><table><tr><th>Qualification</th><th>Body</th><th>Year</th><th>Status</th></tr><tr><td>{AII}</td><td>NVIDIA</td><td>2026</td><td>Achieved</td></tr><tr><td>Dynatrace Professional</td><td>Dynatrace</td><td>2025</td><td>Achieved</td></tr><tr><td>{RHCE}</td><td>Red Hat</td><td>2027</td><td>Exam booked for March</td></tr></table>
<h2>EMPLOYMENT</h2><div class="j"><span>2022 to date</span><span><b>Lead Infrastructure Engineer</b>, Seri Tebrau Hosting<br>Runs 40 GPU nodes and the monitoring around them. Cut unplanned downtime by a third.</span><span>2017 to 2022</span><span><b>Data Centre Technician</b>, Lintang Networks<br>Racked, cabled and patched servers across two sites.</span></div>
<h2>EDUCATION</h2><div class="j"><span>2013 to 2017</span><span>Bachelor of Electrical Engineering, second class upper</span></div>
<h2>LANGUAGES</h2><p>Malay, English, conversational Mandarin</p>{DOC_NOTE}</div>""",
     "pdf", "resume", "Certifications in a table with a status column; one of the three is only a booked exam", "read",
     "FAIZAL IKHWAN BIN OTHMAN", [item(AII, NV), item("Dynatrace Professional", DYN)], ["no_certificate_yet", "confirm_expiry"])

case((816, 1056), """.pg{font-family:Carlito;font-size:16px;line-height:1.5}.h{background:#26413c;color:#fff;padding:40px 64px}.h h1{font-size:36px;line-height:1.1}.b{padding:28px 64px}h2{font-size:20px;color:#26413c;margin:20px 0 6px}ul{padding-left:20px}li{margin:5px 0}p{margin-bottom:8px}.n{font-size:13px;color:#666;padding:34px 64px 0}""",
     f"""<div class="pg"><div class="h"><h1>Joanne Siew Pei Shan</h1>Automation consultant and trainer, Ipoh</div><div class="b"><h2>Profile</h2><p>I help finance and operations teams move off spreadsheets and email approvals. I like small, steady improvements that people actually keep using.</p>
<h2>Selected work</h2><ul><li>Rebuilt a hospital group's purchase approvals in Workato, cutting the average wait from six days to one.</li><li>Moved 80 Jenkins jobs to shared pipelines for an insurer.</li><li>Prepared 14 colleagues for the {CCA} exam; 11 passed.</li><li>Built a chat assistant that answers leave and claims questions.</li></ul>
<h2>Career</h2><p><b>Independent consultant</b>, since 2023</p><p><b>Senior Business Analyst</b>, Kledang Insurance, 2018 to 2023</p><p><b>Business Analyst</b>, Kinta Retail Group, 2014 to 2018</p>
<h2>Tools</h2><p>Workato, Jenkins, Python, SQL, Claude, Dynatrace dashboards</p></div>{DOC_NOTE}</div>
<div class="pg"><div class="n">Joanne Siew Pei Shan, page 2</div><div class="b"><h2>Accreditations and learning</h2><p>I hold Workato's Automation Pro I (2024) and Automation Pro II (2025) certifications, and became an {GENL} in 2026.</p><p>I also attended a two-day Dynatrace Associate preparation workshop in 2025, but have not taken the exam.</p>
<h2>Education</h2><p>Bachelor of Accounting, 2014</p><h2>Volunteering</h2><p>Weekend coding club mentor for secondary school pupils, since 2021</p><h2>References</h2><p>Available on request</p></div>{DOC_NOTE}</div>""",
     "pdf", "resume", "Two pages, certifications in a sentence on page 2; she trained others for one exam and only took a workshop for another", "read",
     "Joanne Siew Pei Shan", [item("Automation Pro I", WOR), item("Automation Pro II", WOR), item(GENL, NV)], ["no_certificate_yet", "confirm_expiry"])

# ---------- picture damage
def desk(im):
    """Phone photo from slightly above: perspective, warm light from one corner, mild blur."""
    h, w = im.shape[:2]; W, H = w + 300, h + 260
    m = cv2.getPerspectiveTransform(np.float32([[0, 0], [w, 0], [w, h], [0, h]]), np.float32([[170, 95], [W - 175, 70], [W - 85, H - 95], [100, H - 60]]))
    wood = np.full((H, W, 3), (70, 104, 142), np.float32) + (np.sin(np.arange(H) / 9)[:, None, None] * 7)
    sheet = cv2.warpPerspective(im, m, (W, H), flags=cv2.INTER_AREA).astype(np.float32)
    mask = cv2.GaussianBlur(cv2.warpPerspective(np.full((h, w), 1, np.float32), m, (W, H)), (0, 0), 1)[..., None]
    y, x = np.mgrid[0:H, 0:W]; light = 1.04 - .42 * np.hypot(x / W, y / H) / 1.41
    out = (sheet * mask + wood * (1 - mask)) * light[..., None] * np.float32([.92, .98, 1.02])
    return cv2.GaussianBlur(np.clip(out + np.random.normal(0, 4, out.shape), 0, 255).astype(np.uint8), (0, 0), 1.1)

def scan(im):
    """Office scan: grey, a little crooked, dark strip along one edge, speckled."""
    g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY); h, w = g.shape
    g = cv2.warpAffine(g, cv2.getRotationMatrix2D((w / 2, h / 2), -1.3, .97), (w, h), borderValue=225).astype(np.float32)
    g *= 1 - .45 * np.exp(-np.arange(w) / 22)[None, :]
    g = g * .9 + 14 + np.random.normal(0, 9, g.shape)
    g[np.random.random(g.shape) < .0004] = 60
    return np.clip(g, 0, 255).astype(np.uint8)

FX = {"desk": (desk, 78), "scan": (scan, 70)}

def main():
    np.random.seed(2026)
    OUT.mkdir(exist_ok=True)
    for old in OUT.glob("B[0-9][0-9].*"): old.unlink()
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROMIUM if Path(CHROMIUM).exists() else None)
        for c in CASES:
            w, h = c["size"]; c["file"] = f"{c['id']}.{c['kind']}"; path = OUT / c["file"]
            pg = b.new_page(viewport=dict(width=w, height=h), device_scale_factor=2 if w < 600 else 1.5)
            pg.set_content(f"<!doctype html><meta charset=utf-8><style>{BASE}.pg{{width:{w}px;height:{h}px}}{c['css']}</style>{c['body']}")
            pg.evaluate("document.fonts.ready")
            if c["kind"] == "pdf": pg.pdf(path=str(path), width=f"{w}px", height=f"{h}px", print_background=True)
            else:
                shot = pg.locator(".pg").first.screenshot()
                if c["kind"] == "jpg":
                    fn, q = FX[c["fx"]]; shot = cv2.imencode(".jpg", fn(to_cv(shot)), [cv2.IMWRITE_JPEG_QUALITY, q])[1].tobytes()
                path.write_bytes(shot)
            pg.close()
        b.close()
    keep = ("id", "file", "level", "trick", "outcome", "name", "items", "flags")
    (HERE / "answers-blind.json").write_text(json.dumps([{k: c[k] for k in keep} for c in CASES], indent=1, ensure_ascii=False) + "\n")
    print(len(CASES), "files")

if __name__ == "__main__": main()
