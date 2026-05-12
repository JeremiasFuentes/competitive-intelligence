import csv
from pathlib import Path
from typing import Iterable

from src.models import ScrapedItem
from src.paths import project_path


def save_results_csv(results: Iterable[ScrapedItem], output_path: str) -> Path:
    rows = [item.to_dict() for item in results]
    path = project_path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    if not rows:
        path.write_text("", encoding="utf-8")
        return path

    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    return path
