"""Generate a fictional sample document set for the Rampur-Devgarh Highway
Improvement Project (RDHIP).

Every page is laid out explicitly so the evaluation questions in
eval/questions.json can name the exact document and page.

Run:  python seed/generate_corpus.py      (writes seed/docs/*.pdf and seed/manifest.json)
"""
from __future__ import annotations

import json
import os
import random
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (PageBreak, Paragraph, SimpleDocTemplate, Spacer,
                                Table, TableStyle)

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "docs")
CORR = os.path.join(HERE, "corrections")

PROJECT = "Rampur-Devgarh Highway Improvement Project (RDHIP)"
EMPLOYER = "State Road Development Authority (SRDA)"

styles = getSampleStyleSheet()
H1 = ParagraphStyle("H1", parent=styles["Heading1"], fontSize=15, spaceAfter=8)
H2 = ParagraphStyle("H2", parent=styles["Heading2"], fontSize=12, spaceBefore=8, spaceAfter=4)
P = ParagraphStyle("P", parent=styles["BodyText"], fontSize=10, leading=13.5, spaceAfter=5)
SMALL = ParagraphStyle("S", parent=P, fontSize=9, leading=11)


# --------------------------------------------------------------------------
# Content helpers.  A document is a list of pages; a page is a list of blocks:
#   ("h1", text) ("h2", text) ("p", text) ("table", caption, rows)
# --------------------------------------------------------------------------

def build_pdf(path: str, title: str, pages: list[list[tuple]]):
    doc = SimpleDocTemplate(path, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm,
                            topMargin=22 * mm, bottomMargin=20 * mm, title=title,
                            author=EMPLOYER)

    def on_page(canvas, d):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.drawString(20 * mm, A4[1] - 12 * mm, f"{PROJECT}  |  {title}")
        canvas.drawRightString(A4[0] - 20 * mm, 10 * mm, f"Page {d.page}")
        canvas.restoreState()

    story = []
    for i, page in enumerate(pages):
        for block in page:
            kind = block[0]
            if kind == "h1":
                story.append(Paragraph(block[1], H1))
            elif kind == "h2":
                story.append(Paragraph(block[1], H2))
            elif kind == "p":
                story.append(Paragraph(block[1], P))
            elif kind == "table":
                caption, rows = block[1], block[2]
                story.append(Paragraph(f"<b>{caption}</b>", P))
                data = [[Paragraph(str(c), SMALL) for c in r] for r in rows]
                ncol = len(rows[0])
                width = (A4[0] - 40 * mm) / ncol
                t = Table(data, colWidths=[width] * ncol, repeatRows=1)
                t.setStyle(TableStyle([
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8e8e8")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]))
                story.append(t)
                story.append(Spacer(1, 6))
        if i < len(pages) - 1:
            story.append(PageBreak())
    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)


def scanned_pdf(path: str, lines: list[str], seed: int):
    """Image-only PDF (no text layer) that imitates a scanned letter."""
    rnd = random.Random(seed)
    w, h = 1654, 2339  # A4 at 200 dpi
    img = Image.new("L", (w, h), 250)
    draw = ImageDraw.Draw(img)
    font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"
    bold_path = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
    font = ImageFont.truetype(font_path, 34) if os.path.exists(font_path) else ImageFont.load_default()
    bold = ImageFont.truetype(bold_path, 38) if os.path.exists(bold_path) else font
    y = 170
    for line in lines:
        f = bold if line.startswith("**") else font
        text = line.strip("*")
        draw.text((150, y), text, fill=25, font=f)
        y += 62 if text else 36
    # speckle noise + slight blur + tiny skew = looks scanned, still OCR-able
    for _ in range(2500):
        x, yy = rnd.randrange(w), rnd.randrange(h)
        draw.point((x, yy), fill=rnd.randrange(120, 220))
    img = img.filter(ImageFilter.GaussianBlur(0.6)).rotate(0.6, fillcolor=250)
    img.convert("RGB").save(path, "PDF", resolution=200.0)


def filler(topic: str, n: int, seed: int) -> list[tuple]:
    """Procedural but readable boiler-plate paragraphs, so that documents have
    realistic length without adding facts that the evaluation relies on."""
    rnd = random.Random(seed)
    starts = ["The Contractor shall", "The Engineer may", "All records relating to", "Unless otherwise agreed,",
              "For the purpose of this section,", "Where the site conditions so require,"]
    mids = ["maintain adequate records of", "co-ordinate with the Employer's field staff regarding",
            "submit a monthly statement covering", "ensure that the methods adopted for", "keep at site a copy of the documents describing"]
    ends = ["the progress of the Works.", "the arrangements for drainage during construction.",
            "the deployment of plant and labour.", "the measures taken to protect existing services.",
            "the quality control activities carried out during the month."]
    out = []
    for _ in range(n):
        s = " ".join(f"{rnd.choice(starts)} {rnd.choice(mids)} {topic} and {rnd.choice(ends)}" for _ in range(3))
        out.append(("p", s))
    return out


# --------------------------------------------------------------------------
# 1. General Conditions of Contract
# --------------------------------------------------------------------------
def gcc_pages():
    return [
        [("h1", "General Conditions of Contract"),
         ("p", f"Employer: {EMPLOYER}. Project: {PROJECT}. These Conditions apply to all three packages: "
               "PKG-1 (Km 0+000 to Km 20+000), PKG-2 (Km 20+000 to Km 40+000) and PKG-3 (Km 40+000 to Km 60+000)."),
         ("h2", "1 Definitions and Interpretation"),
         ("p", "1.1 \"Employer\" means the State Road Development Authority and its legal successors."),
         ("p", "1.2 \"Engineer\" means the person appointed by the Employer to act as the Engineer for the purposes of the Contract."),
         ("p", "1.3 \"Package\" means a stretch of the road awarded as one contract to one Contractor."),
         ("p", "1.4 \"Chainage\" means the distance along the centre line of the road from its start, written as km+m; for example 12+300 means 12.3 km."),
         ("p", "1.5 \"Working day\" means any day other than a Sunday or a gazetted holiday of the State.")],
        [("h2", "2 The Employer"),
         ("p", "2.1 Right of Access to the Site. The Employer shall hand over to the Contractor at least 80 per cent of the "
               "site length of the Package, free of encumbrances, within 30 days of the Commencement Date. The balance "
               "shall be handed over within 150 days of the Commencement Date."),
         ("p", "2.2 Permits and Licences. The Employer shall assist the Contractor in obtaining permits for quarries, "
               "borrow areas and the use of water, where requested in writing."),
         ("p", "2.3 Employer's Personnel. The Employer shall ensure that its personnel co-operate with the Contractor's efforts.")]
        + filler("access to the site", 2, 1),
        [("h2", "3 The Engineer"),
         ("p", "3.1 Engineer's Duties and Authority. The Engineer shall carry out the duties assigned in the Contract and "
               "shall have no authority to amend the Contract."),
         ("p", "3.4 Instructions of the Engineer. Instructions shall be given in writing. Where an oral instruction is given "
               "in an emergency, it shall be confirmed in writing within 2 working days."),
         ("p", "3.5 Determinations. Where the Contract requires the Engineer to determine a matter, the Engineer shall "
               "consult each Party and make a fair determination within 28 days.")] + filler("instructions", 2, 2),
        [("h2", "4 The Contractor"),
         ("p", "4.1 Contractor's General Obligations. The Contractor shall design (to the extent specified), execute and "
               "complete the Works in accordance with the Contract."),
         ("p", "4.3 Contractor's Representative. The Contractor shall appoint a full-time representative at site who is "
               "a graduate civil engineer with at least 15 years of experience in highway works."),
         ("p", "4.9 Quality Assurance. The Contractor shall submit a Quality Assurance Plan to the Engineer within 28 days "
               "of the Commencement Date, prepared in line with the Quality Assurance Manual."),
         ("p", "4.12 Unforeseeable Physical Conditions. If the Contractor encounters adverse physical conditions which "
               "were unforeseeable, the Contractor shall give notice to the Engineer within 14 days of encountering them.")],
        [("h2", "7 Plant, Materials and Workmanship"),
         ("p", "7.3 Inspection. The Contractor shall request inspection of every completed layer by a Request for "
               "Inspection (RFI) raised at least 24 hours before the intended start of the next layer. The Engineer shall "
               "inspect within 48 hours of the RFI, failing which the Contractor may refer the matter to the Team Leader."),
         ("p", "7.4 Testing. Tests shall be carried out at the frequencies given in Table 6.1 of the Quality Assurance Manual."),
         ("p", "7.5 Rejection. If any material or workmanship is found to be defective, the Engineer may reject it by notice "
               "stating the reasons, and the Contractor shall promptly make good the defect.")] + filler("inspection and testing", 1, 3),
        [("h2", "8 Commencement, Delays and Suspension"),
         ("p", "8.1 Commencement of Works. The Engineer shall give the Contractor not less than 7 days' notice of the "
               "Commencement Date, which shall be within 14 days after the Contractor receives the Letter of Acceptance."),
         ("p", "8.2 Time for Completion. The Contractor shall complete the whole of the Works within 30 months from the Commencement Date."),
         ("p", "8.4 Extension of Time for Completion. The Contractor shall be entitled to an extension of time if completion is "
               "or will be delayed by a cause attributable to the Employer, subject to notice under Sub-Clause 20.1."),
         ("p", "8.7 Delay Damages. If the Contractor fails to comply with Sub-Clause 8.2, the Contractor shall pay delay "
               "damages at the rate of 0.05 per cent of the Contract Price for every day of delay, subject to a maximum of "
               "10 per cent of the Contract Price.")],
        [("h2", "10 Taking Over"),
         ("p", "10.1 Taking Over of the Works. The Engineer shall issue the Taking-Over Certificate within 28 days of the "
               "Contractor's application, or reject the application giving reasons."),
         ("h2", "11 Defects Liability"),
         ("p", "11.1 Defects Liability Period. The Defects Liability Period shall be 24 months from the date stated in the "
               "Taking-Over Certificate. Bituminous surfacing shall additionally be maintained for 4 years under the "
               "maintenance obligation in Schedule M."),
         ("p", "11.3 Extension of Defects Liability Period. The Employer may extend the period by not more than 2 years "
               "for an item that cannot be used because of a defect.")] + filler("defects", 1, 4),
        [("h2", "12 Measurement and Evaluation"),
         ("p", "12.1 Works to be Measured. The Works shall be measured jointly by the Engineer and the Contractor each month."),
         ("h2", "13 Variations and Adjustments"),
         ("p", "13.1 Right to Vary. Variations may be initiated by the Engineer at any time prior to issuing the Taking-Over Certificate."),
         ("p", "13.2 Value Engineering. The Contractor may submit a proposal which will reduce the cost of executing the Works; "
               "50 per cent of the saving shall be paid to the Contractor."),
         ("p", "13.3 Variation Procedure. If the Engineer requests a proposal prior to instructing a Variation, the Contractor "
               "shall respond in writing within 14 days, either by giving reasons why it cannot comply or by submitting a "
               "description of the proposed work, a programme for its execution and a proposal for adjustment of the "
               "Contract Price. The Engineer shall respond with approval, disapproval or comments within 14 days of receiving "
               "the proposal. No Variation shall be executed until it is instructed in writing by the Engineer."),
         ("p", "13.8 Adjustments for Changes in Cost. The amounts payable to the Contractor shall be adjusted quarterly for "
               "rises or falls in the cost of labour, fuel, cement, steel and bitumen using the indices in Schedule F.")],
        [("h2", "14 Contract Price and Payment"),
         ("p", "14.2 Advance Payment. The Employer shall make an interest-bearing advance payment of 10 per cent of the "
               "Contract Price in two equal instalments, against an unconditional bank guarantee of 110 per cent of the amount."),
         ("p", "14.3 Application for Interim Payment Certificates. The Contractor shall submit a statement to the Engineer "
               "after the end of each month, not later than the 7th day of the following month."),
         ("p", "14.6 Issue of Interim Payment Certificates. The Engineer shall issue an Interim Payment Certificate within "
               "28 days after receiving the statement and supporting documents."),
         ("p", "14.7 Payment. The Employer shall pay the amount certified in each Interim Payment Certificate within 56 days "
               "after the Engineer receives the statement and supporting documents."),
         ("p", "14.8 Delayed Payment. If the Contractor does not receive payment in accordance with Sub-Clause 14.7, the "
               "Contractor shall be entitled to financing charges at the bank rate plus 3 per cent per annum on the unpaid amount.")],
        [("h2", "15 Termination by Employer"),
         ("p", "15.2 Termination by Employer. The Employer may terminate the Contract if the Contractor abandons the Works "
               "or fails without reasonable excuse to proceed with the Works for 28 consecutive days."),
         ("h2", "16 Suspension and Termination by Contractor"),
         ("p", "16.1 Contractor's Entitlement to Suspend Work. If the Employer fails to make a payment within 42 days after the "
               "period stated in Sub-Clause 14.7, the Contractor may, after giving not less than 21 days' notice, suspend work "
               "or reduce the rate of work.")] + filler("payments", 1, 5),
        [("h2", "17 Risk and Responsibility"),
         ("p", "17.1 Indemnities. Each Party shall indemnify the other against claims arising from its own negligence."),
         ("h2", "18 Insurance"),
         ("p", "18.2 Insurance for Works and Contractor's Equipment. The Contractor shall insure the Works for not less than "
               "110 per cent of the Contract Price under a contractor's all risk policy, from the Commencement Date until the "
               "Taking-Over Certificate is issued.")] + filler("insurance", 2, 6),
        [("h2", "20 Claims, Disputes and Arbitration"),
         ("p", "20.1 Contractor's Claims. If the Contractor considers itself entitled to any extension of time or additional "
               "payment, it shall give notice to the Engineer within 28 days after it became aware of the event. If the "
               "Contractor fails to give notice within 28 days, the time for completion shall not be extended."),
         ("p", "20.2 Appointment of the Dispute Board. Disputes shall be referred to a Dispute Board of three members, one "
               "nominated by each Party and the chairperson agreed by both."),
         ("p", "20.6 Arbitration. Any dispute not settled amicably shall be finally settled by arbitration under the "
               "Arbitration and Conciliation Act, 1996. The seat of arbitration shall be the State capital.")],
    ]


# --------------------------------------------------------------------------
# 2. Technical Specification
# --------------------------------------------------------------------------
def spec_pages():
    return [
        [("h1", "Technical Specification for Road Works"),
         ("h2", "1 General"),
         ("p", "1.1 Scope. This Specification covers the materials and workmanship for earthwork, granular courses and "
               "bituminous courses of the Project road. Layers are built from bottom to top in the order: Embankment, "
               "Subgrade, Granular Sub-Base (GSB), Wet Mix Macadam (WMM), Dense Bituminous Macadam (DBM) and Bituminous Concrete (BC)."),
         ("p", "1.2 Order of Layers. No layer shall be laid on any stretch until the layer below has been approved by the "
               "Engineer over that whole stretch.")] + filler("the specified materials", 2, 11),
        [("h2", "3 Earthwork"),
         ("p", "3.5 Embankment Construction"),
         ("p", "3.5.1 Materials for Embankment. Soil for embankment shall have a liquid limit not exceeding 50 per cent and a "
               "plasticity index not exceeding 25. Fly ash may be used only where approved in writing by the Engineer."),
         ("p", "3.5.2 Thickness of Layers. The embankment shall be built in layers, each with a compacted thickness not "
               "exceeding 250 mm. Each layer shall be compacted and approved before the next layer is placed."),
         ("p", "3.5.3 Compaction of Embankment. Each layer of embankment shall be compacted to not less than 95 per cent "
               "of the maximum dry density (MDD) determined by IS:2720 (Part 8).")],
        [("p", "3.6 Subgrade"),
         ("p", "3.6.1 Material for Subgrade. The top 500 mm of the formation shall be subgrade with a soaked CBR of not less than 8 per cent."),
         ("p", "3.6.2 Compaction of Subgrade. The subgrade shall be compacted to not less than 97 per cent of the MDD."),
         ("p", "3.6.3 Surface Tolerance. The finished subgrade level shall not vary from the design level by more than plus or minus 20 mm.")]
        + filler("subgrade preparation", 2, 12),
        [("h2", "4 Granular Courses"),
         ("p", "4.4 Granular Sub-Base (GSB)"),
         ("p", "4.4.1 Grading. GSB material shall conform to Grading III of Table 400-1 of the national road specifications."),
         ("p", "4.4.2 Thickness. The compacted thickness of GSB shall be 200 mm, laid in one layer."),
         ("p", "4.4.3 Compaction of GSB. GSB shall be compacted to not less than 98 per cent of the MDD."),
         ("p", "4.4.4 Strength. The soaked CBR of GSB material shall be not less than 30 per cent.")],
        filler("granular materials", 4, 13),
        [("p", "4.12 Wet Mix Macadam (WMM)"),
         ("p", "4.12.1 Materials. Coarse aggregate for WMM shall have an aggregate impact value not exceeding 30 per cent and "
               "a combined flakiness and elongation index not exceeding 35 per cent."),
         ("p", "4.12.2 Laying. WMM shall be laid with a paver finisher in layers of compacted thickness between 100 mm and 200 mm."),
         ("p", "4.12.3 Compaction of WMM. Each layer of WMM shall be compacted to not less than 98 per cent of the maximum dry "
               "density determined by IS:2720 (Part 8), using a smooth wheeled vibratory roller of 8 to 10 tonnes."),
         ("p", "4.12.4 Surface Tolerance. The surface of WMM shall not deviate from the design level by more than plus or minus 10 mm."),
         ("p", "4.12.5 Opening to Traffic. No traffic shall be allowed on finished WMM until it has dried and the prime coat has been applied.")],
        [("h2", "5 Bituminous Courses"),
         ("p", "5.2 Prime Coat"),
         ("p", "5.2.1 Rate of Application. The prime coat of medium curing cutback or bitumen emulsion shall be applied at "
               "0.7 to 1.0 kg per square metre on WMM."),
         ("p", "5.2.3 Curing. The primed surface shall be left to cure for at least 24 hours before any bituminous course is laid.")]
        + filler("bituminous works", 2, 14),
        [("p", "5.3 Dense Bituminous Macadam (DBM)"),
         ("p", "5.3.1 Binder. DBM shall use VG-40 grade bitumen with a binder content of not less than 4.5 per cent by weight of total mix."),
         ("p", "5.3.2 Air Voids. The compacted DBM mix shall have air voids between 3 and 6 per cent."),
         ("p", "5.3.3 Compaction of DBM. DBM shall be compacted to not less than 98 per cent of the Marshall density of the job mix."),
         ("p", "5.3.4 Laying Temperature. The temperature of the DBM mix at the time of laying shall not be below 120 degrees Celsius."),
         ("p", "5.3.5 Thickness. DBM shall be laid in a compacted thickness of 50 mm to 100 mm per layer.")],
        [("p", "5.4 Bituminous Concrete (BC)"),
         ("p", "5.4.1 Binder. BC shall use VG-40 grade bitumen with a binder content of not less than 5.4 per cent."),
         ("p", "5.4.2 Thickness. The compacted thickness of BC shall be 40 mm."),
         ("p", "5.4.3 Compaction of BC. BC shall be compacted to not less than 97 per cent of the Marshall density."),
         ("p", "5.4.4 Surface Regularity. The maximum gap under a 3 m straight edge on BC shall not exceed 3 mm.")]
        + filler("surface courses", 2, 15),
        [("h2", "9 Traffic during Construction"),
         ("p", "9.2 Diversions. Where traffic is diverted, the diversion shall have a carriageway width of at least 7.0 m "
               "and shall be maintained by the Contractor at all times."),
         ("p", "9.3 Night Work. Work at night shall be carried out only with lighting of at least 100 lux at the work face.")],
        filler("traffic safety", 4, 16),
    ]


# --------------------------------------------------------------------------
# 3. Quality Assurance Manual (with tables)
# --------------------------------------------------------------------------
TABLE_61 = [
    ["Layer", "Test", "Frequency", "Acceptance criterion"],
    ["Embankment", "Field dry density", "One test per 1000 sq m of each layer", "Not less than 95% of MDD"],
    ["Embankment", "Moisture content", "One test per 250 cu m", "Within 2% of OMC"],
    ["Subgrade", "Soaked CBR", "One test per 3000 cu m", "Not less than 8%"],
    ["Subgrade", "Field dry density", "One test per 500 sq m", "Not less than 97% of MDD"],
    ["GSB", "Gradation", "One test per 200 cu m", "Grading III"],
    ["GSB", "Field dry density", "One test per 500 sq m", "Not less than 98% of MDD"],
    ["WMM", "Gradation", "One test per 100 cu m", "As per Table 400-11"],
    ["WMM", "Field dry density", "One test per 500 sq m", "As per Clause 4.12.3 of the Specification"],
    ["DBM", "Binder content", "Two tests per day per plant", "Not less than 4.5%"],
    ["DBM", "Marshall stability", "Three tests per 400 tonnes of mix", "Not less than 12 kN"],
    ["BC", "Binder content", "Two tests per day per plant", "Not less than 5.4%"],
    ["BC", "Core density", "One core per 700 sq m", "Not less than 97% of Marshall density"],
]
TABLE_62 = [
    ["Layer", "Thickness tolerance", "Surface level tolerance"],
    ["Subgrade", "Not applicable", "+/- 20 mm"],
    ["GSB", "-10 mm", "+/- 15 mm"],
    ["WMM", "-10 mm", "+/- 10 mm"],
    ["DBM", "-6 mm", "+/- 6 mm"],
    ["BC", "-3 mm", "+/- 5 mm"],
]


def qm_pages():
    return [
        [("h1", "Quality Assurance Manual"),
         ("h2", "1 Introduction"),
         ("p", "1.1 Purpose. This Manual sets out the quality assurance system for all packages of the Project, including "
               "the testing frequencies, sampling methods and the handling of non-conformances.")] + filler("quality records", 3, 21),
        [("h2", "2 Organisation"),
         ("p", "2.1 Site Laboratory. Each package shall establish a site laboratory within 60 days of commencement, staffed "
               "by a Materials Engineer with at least 8 years of experience.")] + filler("laboratory testing", 3, 22),
        [("h2", "6 Testing of Materials and Works"),
         ("p", "6.1 Frequency of Tests. Tests on each layer shall be carried out at not less than the frequencies in Table 6.1."),
         ("table", "Table 6.1 Frequency of tests for each layer", TABLE_61)],
        [("p", "6.2 Tolerances. Finished layers shall be within the tolerances in Table 6.2."),
         ("table", "Table 6.2 Thickness and surface level tolerances", TABLE_62),
         ("p", "6.3 Core Sampling of Bituminous Courses. Cores shall be taken from BC at the rate of one core per 700 square "
               "metres of laid area, at locations chosen at random by the Engineer. Core holes shall be filled the same day.")],
        [("p", "6.5 Non-Conformance Reports. A Non-Conformance Report (NCR) shall be raised for every failed test. The "
               "Contractor shall propose corrective action within 3 working days and the NCR shall be closed within 7 working days."),
         ("h2", "8 Calibration of Equipment"),
         ("p", "8.1 Calibration Interval. All laboratory equipment shall be calibrated by an accredited laboratory at intervals "
               "not exceeding 12 months, and the hot mix plant shall be calibrated every 6 months.")] + filler("calibration", 2, 23),
    ]


# --------------------------------------------------------------------------
# 4. Circulars - each amends one named clause from a given date
# --------------------------------------------------------------------------
CIRCULARS = [
    dict(code="CIR-01", issue="2024-06-15", eff="2024-07-01", amends="SPEC", clause="4.12.3",
         subject="Amendment to Clause 4.12.3 of the Technical Specification - Compaction of WMM",
         body=["Following failures in the plate load tests on WMM in PKG-1 and PKG-3, the Competent Authority has reviewed the compaction requirement for Wet Mix Macadam.",
               "Clause 4.12.3 of the Technical Specification is hereby amended. In place of \"not less than 98 per cent of the maximum dry density\" read \"not less than 100 per cent of the maximum dry density\".",
               "The amended requirement applies to all WMM laid on or after 1 July 2024. The rest of Clause 4.12.3 remains unchanged."]),
    dict(code="CIR-02", issue="2024-08-20", eff="2024-09-01", amends="GCC", clause="14.7",
         subject="Amendment to Sub-Clause 14.7 of the General Conditions of Contract - Time for Payment",
         body=["To reduce delays in payments to contractors, the Authority has decided to shorten the time for payment of Interim Payment Certificates.",
               "Sub-Clause 14.7 of the General Conditions of Contract is hereby amended. In place of \"within 56 days\" read \"within 45 days\".",
               "The amendment applies to all statements received by the Engineer on or after 1 September 2024."]),
    dict(code="CIR-03", issue="2025-01-02", eff="2025-01-15", amends="SPEC", clause="5.3.4",
         subject="Amendment to Clause 5.3.4 of the Technical Specification - Laying Temperature of DBM",
         body=["Low temperature at the time of laying has caused poor compaction of DBM during winter months.",
               "Clause 5.3.4 of the Technical Specification is hereby amended. In place of \"shall not be below 120 degrees Celsius\" read \"shall not be below 130 degrees Celsius\".",
               "The amendment is effective from 15 January 2025."]),
    dict(code="CIR-04", issue="2025-02-10", eff="2025-03-01", amends="GCC", clause="8.7",
         subject="Amendment to Sub-Clause 8.7 of the General Conditions of Contract - Delay Damages",
         body=["The Authority has revised the ceiling on delay damages in line with the revised model contract.",
               "Sub-Clause 8.7 is hereby amended. The rate of 0.05 per cent of the Contract Price per day is unchanged, but the maximum is reduced from \"10 per cent\" to \"5 per cent\" of the Contract Price.",
               "The amendment applies to delays occurring on or after 1 March 2025."]),
    dict(code="CIR-05", issue="2025-04-12", eff="2025-05-01", amends="SPEC", clause="3.5.2",
         subject="Amendment to Clause 3.5.2 of the Technical Specification - Thickness of Embankment Layers",
         body=["Field density tests showed poor compaction at the bottom of thick embankment layers.",
               "Clause 3.5.2 of the Technical Specification is hereby amended. In place of \"a compacted thickness not exceeding 250 mm\" read \"a compacted thickness not exceeding 200 mm\".",
               "The amendment applies to all embankment layers placed on or after 1 May 2025."]),
    dict(code="CIR-06", issue="2025-07-18", eff="2025-08-01", amends="QM", clause="6.3",
         subject="Amendment to Clause 6.3 of the Quality Assurance Manual - Core Sampling of BC",
         body=["To improve the reliability of density checks on the wearing course, the sampling rate for cores is being increased.",
               "Clause 6.3 of the Quality Assurance Manual is hereby amended. In place of \"one core per 700 square metres\" read \"one core per 500 square metres\".",
               "The amendment is effective from 1 August 2025."]),
]


def circular_pages(c):
    return [[("h1", f"Circular No. SRDA/RDHIP/{c['code']}"),
             ("p", f"Date of issue: {c['issue']}.  Effective from: {c['eff']}.  Applies to: all packages."),
             ("h2", f"Subject: {c['subject']}")]
            + [("p", f"{i + 1}. {t}") for i, t in enumerate(c["body"])]
            + [("p", "This circular is issued with the approval of the Competent Authority. Chief Engineer, SRDA.")]]


# --------------------------------------------------------------------------
# 5. Minutes of meetings (some tagged to one package)
# --------------------------------------------------------------------------
def mom(num, date, pkg, attendees, items, extra_page=None):
    head = [("h1", f"Minutes of Meeting No. {num:02d} - Monthly Progress Review"),
            ("p", f"Date: {date}.  Package: {'All packages' if pkg == 'ALL' else pkg}.  Venue: Project Office, Rampur."),
            ("p", f"Present: {attendees}.")]
    body = [("p", f"Item {i + 1}. {t}") for i, t in enumerate(items)]
    pages = [head + body]
    if extra_page:
        pages.append(extra_page)
    return pages


MOMS = [
    dict(code="MOM-01", num=1, date="2024-03-12", pkg="ALL", att="Team Leader (Engineer), Project Director SRDA, Contractor representatives of PKG-1, PKG-2 and PKG-3",
         items=["Kick-off of the Project. The Commencement Date of all packages is 1 March 2024.",
                "Safety at night work. At least 4 traffic marshals shall be deployed at every night work site.",
                "Monthly progress review meetings will be held on the first Tuesday of each month at the Project Office.",
                "Contractors to submit Quality Assurance Plans as required by Sub-Clause 4.9."]),
    dict(code="MOM-02", num=2, date="2024-05-08", pkg="PKG-1", att="Resident Engineer PKG-1, Contractor of PKG-1, Electricity Board representative",
         items=["Utility shifting. The 11 kV overhead line at Km 6+400 shall be shifted by the Electricity Board by 30 June 2024.",
                "The Contractor's batching plant at Km 3+200 is approved subject to dust suppression.",
                "The Contractor shall deploy a second paver for WMM from 15 May 2024."]),
    dict(code="MOM-03", num=3, date="2024-06-11", pkg="PKG-2", att="Resident Engineer PKG-2, Contractor of PKG-2, Revenue Officer",
         items=["Borrow area at Km 27+300 near Kherighat village is approved for embankment fill. A haul road of 6 m width shall be maintained.",
                "Land handover. A length of 1.8 km between Km 31+200 and Km 33+000 is yet to be handed over; the Revenue Officer expects completion by 31 August 2024.",
                "The Contractor shall submit a revised programme within 14 days."]),
    dict(code="MOM-04", num=4, date="2024-07-09", pkg="PKG-3", att="Resident Engineer PKG-3, Contractor of PKG-3, Bridge Consultant",
         items=["The hot mix plant at Km 47+500 shall be calibrated before DBM production begins.",
                "Minor bridge at Km 52+100: the foundation is to be redesigned as an open foundation following the revised soil report.",
                "Drainage outfalls between Km 44+000 and Km 46+000 are to be cleaned before the monsoon."]),
    dict(code="MOM-05", num=5, date="2024-09-10", pkg="ALL", att="Team Leader (Engineer), Project Director SRDA, Safety Officers of all packages",
         items=["Safety at night work. At least 6 traffic marshals shall be deployed at every night work site.",
                "A quarterly safety audit of all packages will be carried out by an external auditor.",
                "Contractors to display the emergency contact numbers at every work front."]),
    dict(code="MOM-06", num=6, date="2024-11-12", pkg="PKG-1", att="Resident Engineer PKG-1, Contractor of PKG-1, Accounts Officer SRDA",
         items=["Interim Payment Certificate IPC-7 of PKG-1 for Rs 4.62 crore is pending with the Accounts Officer and will be released by 30 November 2024.",
                "The Contractor's request EOT-1 for an extension of time of 45 days due to the late shifting of the 11 kV line will be examined by the Engineer.",
                "WMM compaction results from Km 8+000 to Km 9+500 to be re-checked against the amended requirement."]),
    dict(code="MOM-07", num=7, date="2025-01-14", pkg="PKG-2", att="Resident Engineer PKG-2, Contractor of PKG-2, Materials Engineer",
         items=["Use of fly ash. The Contractor of PKG-2 is permitted to use pond fly ash from the Tandwa thermal power station in the embankment core between Km 22+000 and Km 25+500, with a maximum blend of 40 per cent by volume and soil cover of 1 m on the sides.",
                "The Contractor shall carry out a trial stretch of 100 m before bulk use of fly ash.",
                "Cross drainage work at Km 36+250 to be completed by 31 March 2025."]),
    dict(code="MOM-08", num=8, date="2025-04-08", pkg="PKG-3", att="Resident Engineer PKG-3, Contractor of PKG-3",
         items=["Monsoon preparedness. A temporary diversion at Km 55+800 shall be built before 31 May 2025.",
                "The quarry at Bharatpur shall continue as the aggregate source for PKG-3.",
                "The Contractor shall stock at least 500 cubic metres of GSB material at Km 58+000 before the monsoon."]),
]


# --------------------------------------------------------------------------
# 6. Other documents
# --------------------------------------------------------------------------
def simple_doc(title, paras, extra_pages=()):
    return [[("h1", title)] + [("p", p) for p in paras]] + list(extra_pages)


OTHERS = [
    dict(code="SCH-MILESTONES", file="contract_schedule_milestones.pdf", type="contract", pkg="ALL", issue="2024-01-10", eff="2024-02-01",
         title="Schedule of Key Dates and Milestones",
         pages=simple_doc("Schedule of Key Dates and Milestones", [
             "Milestone 1: completion of 25 per cent of the physical works within 9 months of the Commencement Date.",
             "Milestone 2: completion of 50 per cent of the physical works within 16 months of the Commencement Date.",
             "Milestone 3: completion of 75 per cent of the physical works within 23 months of the Commencement Date.",
             "Failure to achieve a milestone attracts withholding of 0.1 per cent of the Contract Price per week of delay, refundable on achieving the next milestone."])),
    dict(code="HSE-PLAN", file="plan_health_safety.pdf", type="plan", pkg="ALL", issue="2024-03-01", eff="2024-03-01",
         title="Health and Safety Plan",
         pages=simple_doc("Health and Safety Plan", [
             "All workers at site shall wear helmets, reflective jackets and safety shoes.",
             "The speed limit for construction vehicles inside work zones is 25 km per hour.",
             "A first aid post with a trained first aider shall be provided at every work front with more than 25 workers.",
             "An ambulance shall be available on call within 30 minutes at every package."], [filler("site safety", 5, 31)])),
    dict(code="EMP", file="plan_environment.pdf", type="plan", pkg="ALL", issue="2024-03-01", eff="2024-03-01",
         title="Environmental Management Plan",
         pages=simple_doc("Environmental Management Plan", [
             "Water shall be sprayed on haul roads and earthwork areas at least twice a day to suppress dust.",
             "For every tree felled, ten saplings shall be planted and maintained for three years (compensatory plantation of 1:10).",
             "Hot mix plants shall be located at least 500 m away from habitation and 1 km from schools and hospitals."],
             [filler("environmental safeguards", 4, 32)])),
    dict(code="TMP", file="plan_traffic_management.pdf", type="plan", pkg="ALL", issue="2024-03-20", eff="2024-04-01",
         title="Traffic Management Plan",
         pages=simple_doc("Traffic Management Plan", [
             "Advance warning signs shall be placed 500 m, 250 m and 100 m before every work zone.",
             "Flagmen shall be posted at both ends of every one-way stretch.",
             "Traffic shall not be stopped for more than 15 minutes at a time."], [filler("traffic diversions", 4, 33)])),
    dict(code="MAT-REG-PKG1", file="register_material_approvals_pkg1.pdf", type="register", pkg="PKG-1", issue="2024-08-01", eff="2024-08-01",
         title="Material Approval Register - PKG-1",
         pages=[[("h1", "Material Approval Register - PKG-1"),
                 ("table", "Register of approved materials and sources (PKG-1)", [
                     ["Material", "Source", "Approval date", "Remarks"],
                     ["Soil for embankment", "Borrow area at Km 11+800", "2024-04-02", "LL 38%, PI 14"],
                     ["Coarse aggregate", "Sitapur quarry", "2024-04-20", "AIV 22%"],
                     ["Bitumen VG-40", "Refinery depot at Rampur", "2024-06-15", "Test certificate per lot"],
                     ["Bitumen emulsion", "Approved supplier list", "2024-07-01", "For prime and tack coat"]])]]),
    dict(code="DRG-REG", file="register_drawings.pdf", type="register", pkg="ALL", issue="2024-10-01", eff="2024-10-01",
         title="Drawing Submission Register",
         pages=[[("h1", "Drawing Submission Register"),
                 ("table", "Status of drawings submitted for approval", [
                     ["Drawing", "Package", "Submitted", "Status"],
                     ["Typical cross sections", "All", "2024-03-15", "Approved 2024-04-10"],
                     ["Minor bridge at Km 52+100", "PKG-3", "2024-07-20", "Under review"],
                     ["Toll plaza layout", "PKG-2", "2024-08-05", "Returned with comments"],
                     ["Junction at Km 14+250", "PKG-1", "2024-09-01", "Approved 2024-09-25"]])]]),
    dict(code="SOR", file="contract_schedule_of_rates.pdf", type="contract", pkg="ALL", issue="2024-01-10", eff="2024-02-01",
         title="Schedule of Rates (Extract)",
         pages=[[("h1", "Schedule of Rates (Extract)"),
                 ("table", "Bill of quantities rates for road layers", [
                     ["Item", "Unit", "Rate (Rs)"],
                     ["Embankment with borrow soil", "cu m", "310"],
                     ["Granular Sub-Base", "cu m", "1,850"],
                     ["Wet Mix Macadam", "cu m", "2,240"],
                     ["Dense Bituminous Macadam", "cu m", "9,600"],
                     ["Bituminous Concrete", "cu m", "11,250"]])]]),
]

SCANS = [
    dict(code="SCAN-AGG", file="letter_aggregate_sources_scanned.pdf", type="letter", pkg="ALL", issue="2024-08-20", eff="2024-08-20",
         title="Letter - Approval of Aggregate Sources (scanned)",
         lines=["**STATE ROAD DEVELOPMENT AUTHORITY**", "Project Office, Rampur", "",
                "Letter No. SRDA/RDHIP/QA/112          Date: 20 August 2024", "",
                "**Subject: Approval of stone aggregate sources**", "",
                "The following quarries are approved as sources of", "coarse aggregate for WMM and bituminous works:", "",
                "1. Bharatpur quarry - PKG-3 - Los Angeles abrasion 24 per cent", "2. Sitapur quarry - PKG-1 - Los Angeles abrasion 26 per cent",
                "3. Kalyanpur quarry - PKG-2 - Los Angeles abrasion 28 per cent", "",
                "Each source shall be re-tested every 3 months.", "", "Superintending Engineer (Quality), SRDA"]),
    dict(code="SCAN-MONSOON", file="letter_monsoon_working_scanned.pdf", type="letter", pkg="ALL", issue="2025-06-02", eff="2025-06-15",
         title="Letter - Working during Monsoon (scanned)",
         lines=["**STATE ROAD DEVELOPMENT AUTHORITY**", "Project Office, Rampur", "",
                "Letter No. SRDA/RDHIP/GEN/087          Date: 2 June 2025", "",
                "**Subject: Working arrangements during the monsoon**", "",
                "From 15 June to 30 September, the following applies:", "",
                "1. Bituminous works shall be stopped during rain and", "   until the surface is dry.",
                "2. Normal working hours shall be 06:00 to 18:00.", "3. Each package shall keep a dewatering pump of", "   at least 10 HP at every cross drainage site.", "",
                "Project Director, SRDA"]),
]


def manifest_entry(code, file, title, doc_type, pkg, issue, eff, amends=None, clause=None):
    return dict(code=code, file=file, title=title, doc_type=doc_type, package=pkg,
                issue_date=issue, effective_date=eff, amends_code=amends, amends_clause=clause)


def main():
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(CORR, exist_ok=True)
    manifest = []

    build_pdf(os.path.join(OUT, "contract_general_conditions.pdf"), "General Conditions of Contract", gcc_pages())
    manifest.append(manifest_entry("GCC", "contract_general_conditions.pdf", "General Conditions of Contract",
                                   "contract", "ALL", "2024-01-10", "2024-02-01"))
    build_pdf(os.path.join(OUT, "technical_specification.pdf"), "Technical Specification", spec_pages())
    manifest.append(manifest_entry("SPEC", "technical_specification.pdf", "Technical Specification for Road Works",
                                   "specification", "ALL", "2024-01-10", "2024-02-01"))
    build_pdf(os.path.join(OUT, "quality_assurance_manual.pdf"), "Quality Assurance Manual", qm_pages())
    manifest.append(manifest_entry("QM", "quality_assurance_manual.pdf", "Quality Assurance Manual",
                                   "quality_manual", "ALL", "2024-02-15", "2024-03-01"))

    for c in CIRCULARS:
        fn = f"circular_{c['code'].lower()}.pdf"
        build_pdf(os.path.join(OUT, fn), f"Circular {c['code']}", circular_pages(c))
        manifest.append(manifest_entry(c["code"], fn, f"Circular {c['code']}: {c['subject']}", "circular", "ALL",
                                       c["issue"], c["eff"], c["amends"], c["clause"]))

    for m in MOMS:
        fn = f"minutes_{m['code'].lower()}.pdf"
        build_pdf(os.path.join(OUT, fn), f"Minutes of Meeting {m['num']:02d}", mom(m["num"], m["date"], m["pkg"], m["att"], m["items"]))
        manifest.append(manifest_entry(m["code"], fn, f"Minutes of Meeting No. {m['num']:02d} ({m['date']})", "minutes",
                                       m["pkg"], m["date"], m["date"]))

    for o in OTHERS:
        build_pdf(os.path.join(OUT, o["file"]), o["title"], o["pages"])
        manifest.append(manifest_entry(o["code"], o["file"], o["title"], o["type"], o["pkg"], o["issue"], o["eff"]))

    for i, s in enumerate(SCANS):
        scanned_pdf(os.path.join(OUT, s["file"]), s["lines"], seed=100 + i)
        manifest.append(manifest_entry(s["code"], s["file"], s["title"], s["type"], s["pkg"], s["issue"], s["eff"]))

    # Corrected version of MoM-03 for the "replace a document" demo: the land
    # length and end chainage change.
    m3 = dict(MOMS[2])
    items = list(m3["items"])
    items[1] = ("Land handover. A length of 2.3 km between Km 31+200 and Km 33+500 is yet to be handed over; "
                "the Revenue Officer expects completion by 30 September 2024. (Corrected version: length and end chainage revised.)")
    build_pdf(os.path.join(CORR, "minutes_mom-03_corrected.pdf"), "Minutes of Meeting 03 (corrected)",
              mom(3, m3["date"], m3["pkg"], m3["att"], items))

    with open(os.path.join(HERE, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=2)
    print(f"wrote {len(manifest)} documents to {OUT}")


if __name__ == "__main__":
    sys.exit(main())
