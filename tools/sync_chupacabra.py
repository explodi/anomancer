"""Copies Anomancer's glyphs from La Leyenda del Chupacabra's source into src/.

    python tools/sync_chupacabra.py [path/to/chupacabra] [git ref]

Defaults: ../chupacabra and origin/store-and-text. The glyphs live there as
the MENU font in tools/build-fonts.py (MENU_GLYPHS, MENU_ACCENTS and the
gaps); this reads that file at the ref with git, parses the tables as Python
literals (nothing in it is run), and writes:

- src/glyphs.txt, every glyph as rows of '#' and '.';
- src/SOURCE.txt, where they came from;
- reports/coverage.txt, every character the game's labels use in each language
  (locales/*/labels.json at the same ref) and whether the font has it.
"""
import ast
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from glyphfile import Glyph, write_glyphs, HEADROOM  # noqa: E402


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True,
                          text=True, encoding="utf-8").stdout


def literals(source, names):
    """The values of top-level `NAME = <literal>` assignments."""
    out = {}
    for node in ast.parse(source).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
            if isinstance(target, ast.Name) and target.id in names:
                out[target.id] = ast.literal_eval(node.value)
    missing = set(names) - set(out)
    assert not missing, f"not found in build-fonts.py: {missing}"
    return out


def main():
    repo = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT.parent / "chupacabra"
    ref = sys.argv[2] if len(sys.argv) > 2 else "origin/store-and-text"
    commit = git(repo, "log", "-1", "--format=%h %ad", "--date=short", ref, "--", "tools/build-fonts.py").strip()
    source = git(repo, "show", f"{ref}:tools/build-fonts.py")
    t = literals(source, ["MENU_GLYPHS", "MENU_ACCENTS", "MENU_CAP_HEIGHT", "MENU_LETTER_GAP", "MENU_WORD_GAP"])
    cap, gap, word = t["MENU_CAP_HEIGHT"], t["MENU_LETTER_GAP"], t["MENU_WORD_GAP"]
    assert (cap, gap, word) == (7, 1, 5), (cap, gap, word)

    glyphs = {}
    for ch, rows in t["MENU_GLYPHS"].items():
        assert len(rows) == cap and len({len(r) for r in rows}) == 1, ch
        glyphs[ch] = Glyph(ch, ["." * len(rows[0])] * HEADROOM + rows, len(rows[0]) + gap)
    for ch, (base, accent) in t["MENU_ACCENTS"].items():
        rows = accent + t["MENU_GLYPHS"][base]
        assert len(accent) == HEADROOM and len({len(r) for r in rows}) == 1, ch
        glyphs[ch] = Glyph(ch, rows, len(rows[0]) + gap, f"= {base} + accent")
    glyphs[" "] = Glyph(" ", ["...."] * (HEADROOM + cap), word - gap)
    ordered = sorted(glyphs.values(), key=lambda g: ord(g.char))
    write_glyphs(ROOT / "src" / "glyphs.txt", ordered, f"""
Anomancer's glyphs: the MENU font of La Leyenda del Chupacabra, from
tools/build-fonts.py in the game's repository ({ref}, {commit}).
Written by tools/sync_chupacabra.py; edit them there, or here and keep the two in step.
Each glyph is 10 rows: 3 rows of accent headroom, then the 7-row cap height,
the last row on the baseline. Its advance is its width plus the 1-column letter gap;
a space is 4 more columns, so words stand 5 columns apart.""")
    (ROOT / "src" / "SOURCE.txt").write_text(
        f"La Leyenda del Chupacabra, tools/build-fonts.py at {ref} ({commit}):\n"
        f"MENU_GLYPHS, MENU_ACCENTS, MENU_CAP_HEIGHT={cap}, MENU_LETTER_GAP={gap}, MENU_WORD_GAP={word}\n",
        encoding="utf-8")

    have = set(glyphs) | {chr(ord(c) + 32) for c in glyphs if c.isupper() and c.lower() != c}
    have |= {c.lower() for c in glyphs}
    lines = [f"Characters the game's labels use ({ref}, {commit}), against Anomancer's glyphs.", ""]
    langs = sorted(p.split("/")[1] for p in git(repo, "ls-tree", "-r", "--name-only", ref, "locales").split()
                   if p.endswith("/labels.json"))
    all_ok = True
    for lang in langs:
        labels = json.loads(git(repo, "show", f"{ref}:locales/{lang}/labels.json"))
        text = "".join(v for k, v in labels.items() if not k.endswith("@description") and isinstance(v, str))
        used = sorted(set(text) - {"\n"})
        missing = [c for c in used if c not in have]
        all_ok &= not missing
        lines.append(f"{lang}: uses {''.join(used)!r}")
        lines.append(f"{lang}: missing {''.join(missing)!r}" if missing else f"{lang}: all present")
    lines += ["", "All languages covered." if all_ok else "Some characters are missing (see above)."]
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / "coverage.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{len(ordered)} glyphs from {commit}")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
