"""v1.5.1: answer the brief more directly, from the v1.5 deck.

- Slide 4 (Task 3 asks to justify each component): each flow step's subtitle now says why it is needed, with the
  number behind it (all already in the deck: case table, Appendix A assumption ranges, real-log shares).
- Slide 7 (Task 6 asks what we do if the pilot does not improve the target metrics): an explicit week-12 row,
  "M1 or M2 missed: no scale-up, stay in Assist, fix the slowest stage", and one-line cells so the slide reads faster.
Fonts unchanged; slide 4 stays within its 140-word body budget; main-slide notes stay at or under 1,550 words.

    python scripts/submission/build_deck_v151.py  ->  submission/deck_v1.5/ZeroHop_CaseStudy1_Deck_v1.5.1.pptx
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_deck_v15 as V15
from apply_clarity import esc, once, rewrite, set_text
from apply_evidence import edit_table

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "submission/deck_v1.5/ZeroHop_CaseStudy1_Deck_v1.5.pptx"
OUT = ROOT / "submission/deck_v1.5/ZeroHop_CaseStudy1_Deck_v1.5.1.pptx"

WHY = {  # step subtitle -> why the step is needed (source)
    "Text 26": "Picker misroutes 24%",        # case table: 2,924 / 12,000
    "Text 30": "A misroute costs 6–14 h",     # Appendix A: extra hours per misroute
    "Text 34": "9–25% need no person",        # Appendix A: self-fix share
    "Text 38": "30% waits on user",       # Appendix A: real log, time waiting on the user
    "Text 42": "VPN: 35–55% approval wait",   # Appendix A: approval wait share
    "Text 46": "Keeps precision ≥ 95%",       # slide 5: the 95% routing rule; corrections retrain weekly
}


def slide4(x: str) -> str:
    for name, text in WHY.items():
        x = set_text(x, "s4", text, name=name)
    x = once(x, "Start with a clearer form plus keyword rules;", "Start with form + keyword rules;", "s4 box 1")
    x = once(x, "by ≥ 5 percentage points:", "by ≥ 5 points:", "s4 box 2")
    return set_text(x, "s4", "Of hours saved, routing gives 17%; fields and fixes about half.", name="lever sentence")


def slide7(x: str) -> str:
    x = edit_table(x, "risk table", {
        (1, 1): "≥ 10% of hours wait on the employee; else re-run",
        (2, 1): "Offline on past tickets: ≥ 50% right, else manual",
        (3, 1): "≥ 25% of open time queued; else drop queue order",
    })
    return edit_table(x, "plan b table", {
        (2, 1): "Relabel from re-route reasons; fix team boundaries",
        (3, 0): "Week 12: M1 or M2 missed",
        (3, 1): "No scale-up; stay in Assist; fix the slowest stage",
        (4, 0): "Any week: more unresolved",
        (4, 1): "Back to Assist; stop auto-close (stop rule)",
    })


N7_OLD = "Each gets a week-two check; weeks six and twelve are the next tripwires."
N7_NEW = (N7_OLD + " If M1 or M2 is missed at week twelve, we do not scale: the categories stay in Assist and effort moves "
          "to the slowest stage the time split shows, usually approvals or capacity.")


def deck_part(name: str, data: bytes) -> bytes:
    if not name.endswith(".xml"):
        return data
    x = data.decode("utf-8")
    if name == "ppt/slides/slide4.xml":
        x = slide4(x)
    elif name == "ppt/slides/slide7.xml":
        x = slide7(x)
    elif name == "ppt/notesSlides/notesSlide7.xml":
        x = once(x, esc(N7_OLD), esc(N7_NEW), "notes 7")
    return x.encode("utf-8")


def main() -> None:
    shutil.copyfile(SRC, OUT)
    rewrite(OUT, deck_part)
    w = V15.notes_words(OUT)
    total = sum(w[i] for i in range(1, 8))
    print("notes words", w, "main 1–7:", total)
    if total > V15.NOTES_MAX:
        sys.exit(f"main notes {total} > {V15.NOTES_MAX}")


if __name__ == "__main__":
    main()
