"""Checks that Anomancer draws every character La Leyenda del Chupacabra's labels use.

    python tools/check_coverage.py [path/to/chupacabra] [git ref] [extra labels.json ...]

Defaults: ../chupacabra and origin/store-and-text. Reads locales/*/labels.json
at the ref (and any extra labels.json files given, such as a translation not
yet committed), and checks each character against fonts/Anomancer.ttf.
Writes reports/coverage.txt; exits 1 if a character is missing.
"""
import json
import subprocess
import sys
from pathlib import Path

from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True,
                          text=True, encoding="utf-8").stdout


def label_text(labels):
    return "".join(v for k, v in labels.items() if not k.endswith("@description") and isinstance(v, str))


def main():
    repo = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT.parent / "chupacabra"
    ref = sys.argv[2] if len(sys.argv) > 2 else "origin/store-and-text"
    extra = [Path(p) for p in sys.argv[3:]]
    cmap = TTFont(ROOT / "fonts" / "Anomancer.ttf").getBestCmap()
    commit = git(repo, "log", "-1", "--format=%h %ad", "--date=short", ref).strip()
    sources = {}
    for path in git(repo, "ls-tree", "-r", "--name-only", ref, "locales").split():
        if path.endswith("/labels.json"):
            sources[path.split("/")[1]] = json.loads(git(repo, "show", f"{ref}:{path}"))
    for path in extra:
        sources[f"{path.parent.name} (not yet committed)"] = json.loads(path.read_text(encoding="utf-8"))
    lines = [f"Characters La Leyenda del Chupacabra's labels use ({ref}, {commit}), against fonts/Anomancer.ttf.", ""]
    ok = True
    for name, labels in sorted(sources.items()):
        used = sorted(set(label_text(labels)) - {"\n"})
        missing = [c for c in used if ord(c) not in cmap]
        ok &= not missing
        lines.append(f"{name}: uses {''.join(used)!r}")
        lines.append(f"{name}: missing {''.join(missing)!r}" if missing else f"{name}: all present")
    lines += ["", "All covered." if ok else "Some characters are missing (see above)."]
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / "coverage.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
