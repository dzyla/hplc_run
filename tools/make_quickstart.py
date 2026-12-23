#!/usr/bin/env python3
"""Make the two-page printed guide (US Letter). Needs reportlab.   make_quickstart.py OUT.pdf [ssh-login]"""
import sys
from reportlab.lib.colors import HexColor as C
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle as S
from reportlab.lib.units import inch
from reportlab.platypus import KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
OUT = sys.argv[1]; LOGIN = sys.argv[2] if len(sys.argv) > 2 else "&lt;user&gt;@&lt;pi-address&gt;"
ink, W = C("#191919"), 7.3 * inch
b = S("b", fontName="Helvetica", fontSize=10.2, leading=13.4, textColor=ink)
h1 = S("h1", parent=b, fontName="Helvetica-Bold", fontSize=20, leading=24)
h2 = S("h2", parent=b, fontName="Helvetica-Bold", fontSize=12.5, leading=15, spaceBefore=8, spaceAfter=3)
code = S("c", parent=b, fontName="Courier-Bold", fontSize=8.9, leading=12)
P = lambda t, s=b: Paragraph(t, s)


def steps(items, box=True):
    t = Table([[("" if box else P(f"<b>{i}</b>")), P(x)] for i, x in enumerate(items, 1)], colWidths=[0.27 * inch, W - 0.27 * inch])
    st = [("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 2), ("TOPPADDING", (0, 0), (-1, -1), 1.6), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.6)]
    t.setStyle(TableStyle(st))
    if box: t = Table([[Box(), P(x)] for x in items], colWidths=[0.27 * inch, W - 0.27 * inch], style=TableStyle(st))
    return t


from reportlab.platypus import Flowable
class Box(Flowable):
    def wrap(self, w, h): return 11, 13
    def draw(self): self.canv.setLineWidth(0.9); self.canv.rect(1, 1.5, 9, 9)


def grid(rows, widths, head=True):
    t = Table([[P(("<b>%s</b>" % c) if head and i == 0 else c) for c in r] for i, r in enumerate(rows)], colWidths=[w * inch for w in widths])
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, C("#9a9a9a")), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("BACKGROUND", (0, 0), (-1, 0), C("#e9e9e9") if head else C("#ffffff")),
                           ("TOPPADDING", (0, 0), (-1, -1), 2.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
    return t


def cmd(*lines):
    t = Table([[P("<br/>".join(lines), code)]], colWidths=[W]); t.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.5, C("#9a9a9a")), ("BACKGROUND", (0, 0), (-1, -1), C("#f4f4f4")), ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
    return t


stop = Table([[P("<b>LEAK, HIGH PRESSURE OR SMOKE:</b> switch the pump off <b>at the instrument</b> (power switch on the pump). "
                 "Do not try to stop it from the computer first. Then tell the person responsible.", S("w", parent=b, fontSize=11.2, leading=14.5))]], colWidths=[W])
stop.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 2, ink), ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 8), ("LEFTPADDING", (0, 0), (-1, -1), 8)]))
page1 = [
    P("Agilent 1260 HPLC: quick guide", h1), P("Person responsible: ______________________    Phone: ______________________"), Spacer(1, 7), stop,
    P("1. Before you start", h2), steps([
        "<b>Buffer:</b> filtered (0.22 µm), degassed, enough for the whole run. The solvent line is in the bottle, below the liquid.",
        "<b>Waste</b> bottle has room.  <b>Vial 2</b> holds fresh water: it washes the needle. <b>Never put a sample in position 2.</b>",
        "<b>Samples:</b> spun or filtered, no particles, no air bubble at the bottom of the vial. Prepared in the running buffer.",
        "<b>Column:</b> you know which one is fitted, or that none is. Flow direction follows the arrow. No drips at the fittings.",
        "<b>Purge valve closed.</b>"]),
    P("2. Switch on", h2), steps([
        "Modules on, then the PC, then ChemStation. Wait until every module is online.",
        "Switch the UV and fluorescence lamps on. For good baselines let them warm up for 45 min.",
        "To run from the Pi, type in the ChemStation command line, one after the other:"]),
    cmd(r'macro "Z:\macros\hplc_talk.mac"', "HPLCTalk_Run"), P("ChemStation then shows “executing macro” all the time. That is normal."),
    P("3. After changing the buffer: wash the line", h2), steps([
        "<b>Open the purge valve.</b> Pump at up to 5 mL/min for about 5 min. The pressure must stay near zero.",
        "Pump <b>off</b> first, then <b>close the purge valve</b>. Never pump 5 mL/min with the valve closed.",
        "Never go straight from salt buffer to strong organic solvent, or back: wash with water in between."]),
    P("4. Superdex 200 Increase 10/300: limits", h2),
    grid([["", "Limit"], ["Flow", "0.75 mL/min recommended by the maker (water, room temperature). Our methods use 0.8. Never above 1.8."],
          ["Pressure", "Gel bed below 40 bar, column hardware 50 bar. The pump also reads the thin tubing, so its number is higher."],
          ["20% ethanol or cold", "Much lower flow: see the column’s instructions. These liquids are thicker."],
          ["Always", "Raise the flow slowly. Never let the column run dry. Pressure higher than usual: stop and ask."]], [1.45, 5.85]),
    P("5. Methods", h2),
    grid([["Method", "Use", "Column"], ["PI_SEC_RUN", "Protein: UV 280, 260, 350 nm and fluorescence. 40 min", "Superdex"],
          ["PI_SEC_FLSPEC", "The same, with emission spectra", "Superdex"], ["PI_FIA_TRP", "Protein fluorescence spectra (tryptophan). 0.4 mL/min, 3 min", "<b>None</b>"],
          ["PI_FIA_FLUOR", "Fluorescein test. 0.4 mL/min, 5 min", "<b>None</b>"]], [1.5, 4.6, 1.2]),
]
page2 = [
    P("6. Run samples from the Pi", h2), P("On your own computer (Tailscale on):"), cmd(f"ssh {LOGIN}", "cd ~/hplc-gate"),
    Spacer(1, 4), P("<b>With the column:</b> each injection follows when the run before it is over (position:name):"), cmd("python3 hplc_run.py vials --setup column --vials 11:proteinA 12:proteinB --check"),
    Spacer(1, 4), P("<b>Without a column:</b> positions 11 to 20, one injection every 8 min:"), cmd("python3 hplc_run.py vials --setup nocolumn --vials 11-20:test --every 8 --check"),
    Spacer(1, 4), P("<b>The same vial over time</b>, with 30, 60 and 120 min of standby in between:"), cmd("python3 hplc_run.py course --setup column --vial 11 --name proteinA --waits 30 60 120 --check"),
    Spacer(1, 4), steps(["Read the plan it prints: right setup (column or no column), right vials, right method, enough buffer.",
        "<b>--check</b> tests everything without injecting. If it says “check passed”, run the same line with <b>--go</b> instead.",
        "Stay until the first injection is in: look for leaks and at the pressure.",
        "Hands off ChemStation until it says “run finished” and “pump off”. For long runs type <b>tmux</b> first.",
        "No answer? <b>Do not send it again.</b> Look at the ChemStation screen first."]),
    P("7. Your data", h2), P(r"On the PC: <b>Z:\data</b>, one folder per injection, with a plot (<b>001-0101_plots.png</b>) and CSV files. ChemStation’s originals are in "
      r"C:\Chem32\1\DATA. Copy your data to your own storage the same day."),
    P("8. When you finish", h2), steps(["Pump off and both lamps off. Check it: the scheduler does this itself at the end.",
        "Do not leave salt buffer or guanidine in the system. Wash with water. Store the column as its instructions say.",
        "Remove your vials. Wipe up drips. Write in the logbook: name, date, column, buffer, pressure, problems.",
        "On Remote Desktop: close the window. <b>Do not sign out</b>, that closes ChemStation."]),
    P("9. If something is wrong", h2),
    grid([["You see", "Do this"],
          ["Pressure rises or is higher than usual", "Stop the pump. Something is blocked: ask before you go on."],
          ["Pressure jumps up and down, or is zero", "Air, an empty bottle or a leak. Stop the pump and look."],
          ["“UV lamp not ready”, lamp will not light", "Pump off. Switch the DAD off, wait 2 min, switch it on. All modules go offline for a while. Start the macro again if needed."],
          ["UV peak with a flat top, above 1500 mAU", "Sample too strong: dilute it. An overloaded fluorescence detector shows <b>zero</b>."],
          ["“No answer from ChemStation”", "Is a box open on the PC screen? Read it. Then run HPLCTalk_Run again."],
          ["A box asks to save a method", "Read the name. If you did not change that method, click No or Cancel."]], [2.5, 4.8]),
]


def foot(c, d):
    c.setFont("Helvetica", 8); c.setFillColor(C("#555555")); c.drawString(0.6 * inch, 0.38 * inch, "Full guide: github.com/dzyla/hplc_run (RUNBOOK.md)"); c.drawRightString(7.9 * inch, 0.38 * inch, f"Version 2026-12-23, page {d.page} of 2")


SimpleDocTemplate(OUT, pagesize=letter, leftMargin=0.6 * inch, rightMargin=0.6 * inch, topMargin=0.45 * inch, bottomMargin=0.6 * inch,
                  title="Agilent 1260 HPLC: quick guide", author="").build(page1 + [PageBreak()] + page2, onFirstPage=foot, onLaterPages=foot)
