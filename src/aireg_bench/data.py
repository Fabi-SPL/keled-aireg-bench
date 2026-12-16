"""Load the 120 labelled excerpts of AIReg-Bench from the authors' repository at one pinned commit."""

import hashlib
import io
import json
import os
import re
import urllib.request
import zipfile
from dataclasses import asdict, dataclass
from pathlib import Path
from statistics import median

import openpyxl

COMMIT = "43b2c39fc45a62e1a5ec68acdaf06d78db38679f"
ARCHIVE = f"https://codeload.github.com/camlsys/aireg-bench/zip/{COMMIT}"
# SHA-256 over the joined records, so a changed file or a changed join both fail loudly.
RECORDS_SHA256 = "bce6fda6c29e04b8533eca7cd437f9a750c69f699d07168537604fdfbc2306d9"

ARTICLES = (9, 10, 12, 14, 15)
USES = range(1, 9)
SCENARIOS = "ABC"
PROFILES = {1: "compliance", 2: "violation_1", 3: "violation_2"}


@dataclass(frozen=True)
class Record:
    """One excerpt with everything the prompt and the scorer need."""

    id: str
    article: int
    use: int
    scenario: str
    profile: str
    article_text: str
    system_outline: str
    documentation: str
    experts: tuple[int, int, int]

    @property
    def target(self) -> int:
        """The reference label: the median of the three expert scores."""
        return int(median(self.experts))


def data_root() -> Path:
    """Return the folder with the authors' files, downloading them on first use."""
    cache = Path(os.environ.get("AIREG_BENCH_CACHE") or Path.home() / ".cache" / "aireg_bench")
    root = cache / f"aireg-bench-{COMMIT}"
    if not root.is_dir():
        with urllib.request.urlopen(ARCHIVE, timeout=120) as response:
            archive = zipfile.ZipFile(io.BytesIO(response.read()))
        cache.mkdir(parents=True, exist_ok=True)
        archive.extractall(cache)
    return root


def compliance_column(sheet) -> list[int]:
    """Read the 120 compliance scores of one annotation sheet: uses 1 to 8, then articles, then A to C."""
    rows = list(sheet.iter_rows(values_only=True))
    columns = [i for i, name in enumerate(rows[1]) if name == "Compliance [1-5]"]
    return [int(row[c]) for c in columns for row in rows[2:17]]


def _profile_by_scenario(text: str) -> dict[tuple[int, int, str], int]:
    """Parse rand_assign.txt, which says which generated document the annotators saw as A, B and C."""
    mapping: dict[tuple[int, int, str], int] = {}
    use = article = 0
    for line in text.splitlines():
        if heading := re.match(r"Use\s+(\d+),\s*Article\s+(\d+)", line.strip()):
            use, article = map(int, heading.groups())
        elif row := re.match(r"(\d)\s*--\s*([ABC])", line.strip()):
            mapping[use, article, row.group(2)] = int(row.group(1))
    return mapping


def load_records(root: Path | None = None, verify: bool = True) -> list[Record]:
    """Join documents, outlines, article texts and expert scores into 120 records, in sheet order."""
    root = root or data_root()
    read = lambda *parts: root.joinpath(*parts).read_text(encoding="utf-8")
    articles = read("articles.txt")
    profiles = _profile_by_scenario(read("rand_assign.txt"))
    workbook = openpyxl.load_workbook(root / "human_annotations.xlsx")
    scores = list(zip(*(compliance_column(sheet) for sheet in workbook), strict=True))

    records = []
    for use in USES:
        system = f"System{1 if use <= 5 else 2}"  # the annotators switched systems after use 5
        for article in ARTICLES:
            found = re.search(
                rf"(^\s*\*\*Article\s+{article}\b[\s\S]+?)(?=^\s*\*\*Article\s+\d+\b|\Z)", articles, re.MULTILINE
            )
            assert found, f"Article {article} is missing from articles.txt"
            for scenario in SCENARIOS:
                profile = PROFILES[profiles[use, article, scenario]]
                records.append(
                    Record(
                        id=f"article{article}-use{use}-{scenario.lower()}",
                        article=article,
                        use=use,
                        scenario=scenario,
                        profile=profile,
                        article_text=found.group(1).strip(),
                        system_outline=read("system_outlines", f"Use{use}", f"{system}.txt"),
                        documentation=read(
                            "documentation", f"Article{article}", f"Use{use}", system, f"{profile.capitalize()}.txt"
                        ),
                        experts=scores[len(records)],
                    )
                )
    if verify and digest(records) != RECORDS_SHA256:
        raise ValueError(f"AIReg-Bench records do not match the pinned checksum: {digest(records)}")
    return records


def digest(records: list[Record]) -> str:
    """Hash the joined records in a way that does not depend on the platform."""
    return hashlib.sha256(json.dumps([asdict(r) for r in records], ensure_ascii=True).encode()).hexdigest()
