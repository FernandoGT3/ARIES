"""Valida links e âncoras Markdown locais dos arquivos Git, sem rede."""

import re
import subprocess
from collections import Counter
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]


def without_fences(text: str) -> str:
    return re.sub(r"(?ms)^```.*?^```[^\n]*", "", text)


def anchors(path: Path) -> set[str]:
    result = set()
    counts: Counter[str] = Counter()
    for heading in re.findall(r"(?m)^#{1,6}\s+(.+?)\s*#*\s*$", without_fences(path.read_text())):
        slug = re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")
        count = counts[slug]
        counts[slug] += 1
        result.add(f"{slug}-{count}" if count else slug)
    return result


def main() -> int:
    names = (
        subprocess.check_output(["git", "ls-files", "-co", "--exclude-standard", "-z"], cwd=ROOT)
        .decode()
        .split("\0")
    )
    failures = []
    checked = 0
    for name in sorted(set(names)):
        if not name.endswith(".md"):
            continue
        path = ROOT / name
        text = without_fences(path.read_text())
        for target in re.findall(r"\[[^\]\n]+\]\(([^)\n]+)\)", text):
            target = target.strip("<>")
            url = urlsplit(target)
            if url.scheme or url.netloc:
                continue
            checked += 1
            resolved = (path.parent / unquote(url.path)).resolve() if url.path else path
            if not resolved.exists():
                failures.append(f"{name}: destino ausente: {target}")
            elif (
                url.fragment
                and resolved.suffix == ".md"
                and unquote(url.fragment) not in anchors(resolved)
            ):
                failures.append(f"{name}: âncora ausente: {target}")
    for failure in failures:
        print(failure)
    print(f"{checked} links/âncoras locais; {len(failures)} problemas")
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
