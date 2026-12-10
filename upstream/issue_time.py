"""Ticket 7 (partial): the cell universe knowable at a fall-2024 issue date.

The released cell table keeps only forest cells with >= 20/25 valid pixels in EVERY summer
2023-2026 (grid2.py complete_4yr), so it already uses 2025 and 2026 images to decide which
cells exist. At a fall-2024 issue only 2023 and 2024 are known. This writes the forest cells
that pass the 2023/2024 rule but were dropped by the later-image rule, so neighbourhood counts
and candidate universes can be formed before any later label availability is known.

Output: data/derived/v2/issue_time_fall2024_extra_cells.csv. The perimeter (NBAC version
20260513) is still a later product; an archived perimeter available in fall 2024 is needed for
a genuinely dated replay and is not in the package.
"""
from __future__ import annotations

import pandas as pd

from .common import package_data


def build() -> dict:
    from .build import DERIVED
    a = pd.read_csv(package_data() / "jasper_100m_cells_all.csv",
                    usecols=["cell_id", "x_utm", "y_utm", "forest_2021", "valid_px_2023", "valid_px_2024", "complete_4yr",
                             "dnbr_x1000", "valid_px_2025", "valid_px_2026"])
    issue = a.forest_2021 & (a.valid_px_2023 >= 20) & (a.valid_px_2024 >= 20)
    extra = a[issue & ~a.complete_4yr]
    extra.to_csv(DERIVED / "issue_time_fall2024_extra_cells.csv", index=False)
    return {"issue_time_forest_cells": int(issue.sum()), "released_forest_cells": int((a.forest_2021 & a.complete_4yr).sum()),
            "dropped_by_later_images": int(len(extra))}


if __name__ == "__main__":
    print(build())
