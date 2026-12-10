"""Build derived data version v2 from the extracted package: python -m upstream.build [RASTER_OUTDIR]

v1 = data/raw/ (the package tables as released, unchanged).
v2 = data/derived/v2/: corrected heat load for both fires (ticket 2) and the Chetamon
initial-condition cohort and seed distance (ticket 3). The pipeline applies v2 on top of v1
(pipeline/load.py) and checks the parent checksums recorded in data/derived/v2/VERSION.json.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DERIVED = ROOT / "data" / "derived" / "v2"


def main(argv: list[str]) -> int:
    from . import biodiversity, chetamon_initial, heat_load, issue_time
    from .common import sha256
    outdir = Path(argv[1]) if len(argv) > 1 else Path("/tmp/jasper_upstream_v2")
    heat_load.main(["", str(outdir)])
    chetamon_initial.main([""])
    biodiversity.build()
    print(issue_time.build())
    raw = ROOT / "data" / "raw"
    version = {
        "version": "v2",
        "built_by": "python -m upstream.build",
        "changes": ["ticket 2: heat_load_index re-folded (McCune & Keon 2002 Eq. 1, circular fold about 45 deg)",
                    "ticket 3: Chetamon initial seed distance, initial QA and eligibility fields",
                    "ticket 5: post-fire research-grade iNaturalist records joined to cells",
                    "ticket 7: forest cells knowable at a fall-2024 issue but dropped by the 2025-2026 image rule"],
        "parents_v1": {p.name: sha256(p) for p in sorted(raw.glob("*.csv"))},
        "files": {p.name: sha256(p) for p in sorted(DERIVED.glob("*")) if p.name != "VERSION.json"},
    }
    (DERIVED / "VERSION.json").write_text(json.dumps(version, indent=1) + "\n")
    print("wrote", DERIVED / "VERSION.json")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
