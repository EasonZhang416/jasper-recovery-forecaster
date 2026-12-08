"""Writing check: humanize-writing scanner on interface prose and README, and Flesch-Kincaid
grade for main-screen text (map, legend, tour, glossary). Usage: python tests/site/writing.py <text-dir> <scan.py>"""
import json, re, subprocess, sys
from pathlib import Path

def syllables(word: str) -> int:
    w = re.sub(r"[^a-z]", "", word.lower())
    if not w:
        return 0
    if len(w) <= 3:
        return 1
    w = re.sub(r"(?:[^laeiouy]es|ed|[^laeiouy]e)$", "", w)
    w = re.sub(r"^y", "", w)
    return max(1, len(re.findall(r"[aeiouy]{1,2}", w)))


def fk_grade(text: str) -> float:
    """Flesch-Kincaid grade level with a standard vowel-group syllable count."""
    sents = [s for s in re.split(r"[.!?]+\s|\n\n", text) if re.search(r"[A-Za-z]", s)]
    words = re.findall(r"[A-Za-z][A-Za-z'-]*", text)
    if not words:
        return 0.0
    syl = sum(syllables(w) for w in words)
    return 0.39 * len(words) / max(1, len(sents)) + 11.8 * syl / len(words) - 15.59


text_dir, scan = Path(sys.argv[1]), sys.argv[2]
root = Path(__file__).resolve().parents[2]
js = (root / "site/js/text.js").read_text()
tour_gloss = "\n\n".join(m for m in re.findall(r'"([^"]{40,})"', js))
(text_dir / "text-glossary-tour.txt").write_text(tour_gloss)
# Official licence names use an en dash ("Open Government Licence – Canada"); allowed by name.
allow = ["–"]
out = {"scan": {}, "fk": {}}
for f in sorted(text_dir.glob("text-*.txt")) + [root / "README.md"]:
    r = subprocess.run([sys.executable, "-I", scan, str(f), "--lang", "en"] + sum([["--allow", a] for a in allow], []),
                       capture_output=True, text=True)
    out["scan"][f.name] = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr.strip()[-200:]
main = ["text-map-greenness.txt", "text-map-gap.txt", "text-map-risk.txt", "text-map-forecast.txt", "text-tour.txt", "text-glossary-tour.txt", "text-replant.txt"]
for n in main:
    t = (text_dir / n).read_text()
    out["fk"][n] = round(fk_grade(t), 1)
print(json.dumps(out, indent=1))
(text_dir / "writing.json").write_text(json.dumps(out, indent=1))
