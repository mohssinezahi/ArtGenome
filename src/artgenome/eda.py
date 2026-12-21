"""Descriptive EDA of the selected sample, never inferred museum-wide statistics."""

import html
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
from PIL import Image, ImageDraw, ImageOps

from artgenome.pipeline import read_manifest
from artgenome.storage import digest, utc_now, write_json

EDA_FIELDS = [
    "title",
    "artist",
    "culture",
    "medium",
    "period",
    "country",
    "object_date",
    "date_midpoint",
    "classification",
    "artist_nationality",
]


def completeness_table(frame: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for category, group in frame.groupby("category", sort=True):
        for field in EDA_FIELDS:
            known = int(group[field].notna().sum())
            rows.append(
                {
                    "category": category,
                    "field": field,
                    "known": known,
                    "missing": len(group) - known,
                    "total": len(group),
                    "completeness_percent": 100 * known / len(group),
                }
            )
    return pd.DataFrame(rows)


def count_values(frame: pd.DataFrame, field: str) -> pd.DataFrame:
    return (
        frame[field].fillna("[missing]").value_counts().rename_axis(field).reset_index(name="count")
    )


def contact_sheet(root: Path, frame: pd.DataFrame, destination: Path) -> None:
    categories = sorted(frame["category"].unique())
    canvas = Image.new("RGB", (1000, 220 * len(categories)), "#f5f2eb")
    draw = ImageDraw.Draw(canvas)
    for category_index, category in enumerate(categories):
        group = frame.loc[frame["category"] == category].sort_values("object_id").head(5)
        for index, row in enumerate(group.to_dict("records")):
            with Image.open(root / row["image_path"]) as image:
                thumb = ImageOps.contain(ImageOps.exif_transpose(image).convert("RGB"), (185, 175))
                canvas.paste(
                    thumb, (index * 200 + (200 - thumb.width) // 2, category_index * 220 + 5)
                )
            draw.text(
                (index * 200 + 8, category_index * 220 + 185),
                f"{category} | {row['object_id']}",
                fill="#222222",
            )
    canvas.save(destination, quality=90)


def analyze(root: Path) -> dict:
    frame = read_manifest(root)
    output = root / "reports/eda"
    output.mkdir(parents=True, exist_ok=True)
    completeness = completeness_table(frame)
    completeness.to_csv(output / "completeness_by_category.csv", index=False)
    missingness = pd.DataFrame(
        {
            "field": EDA_FIELDS,
            "missing_percent": [frame[field].isna().mean() * 100 for field in EDA_FIELDS],
        }
    )
    missingness.to_csv(output / "missingness.csv", index=False)
    figures = []
    for field in (
        "category",
        "classification",
        "culture",
        "artist",
        "medium",
        "department",
        "period",
    ):
        counts = count_values(frame, field)
        counts.to_csv(output / f"{field}_counts.csv", index=False)
        figures.append(
            px.bar(
                counts.head(15),
                x=field,
                y="count",
                title=f"{field.replace('_', ' ').title()}: up to 15 most frequent values",
            )
        )
    figures.append(
        px.bar(
            missingness,
            x="field",
            y="missing_percent",
            title="Missing metadata in this selected sample (%)",
        )
    )
    matrix = completeness.pivot(index="category", columns="field", values="completeness_percent")
    figures.append(
        px.imshow(
            matrix,
            zmin=0,
            zmax=100,
            text_auto=".1f",
            title="Metadata completeness by category (%)",
            aspect="auto",
        )
    )
    dates = frame.dropna(subset=["date_midpoint"]).copy()
    dates[
        [
            "object_id",
            "category",
            "object_date",
            "date_begin",
            "date_end",
            "date_midpoint",
            "date_span",
        ]
    ].to_csv(output / "date_ranges.csv", index=False)
    if not dates.empty:
        figures.append(
            px.histogram(
                dates,
                x="date_midpoint",
                color="category",
                nbins=40,
                barmode="overlay",
                opacity=0.6,
                title="Catalog date midpoints (approximate; negative years are BCE)",
            )
        )
        figures.append(
            px.box(
                dates,
                x="category",
                y="date_span",
                title="Width of catalog date ranges (years; no precision implied)",
            )
        )
    dimensions = frame.copy()
    dimensions["aspect_ratio"] = dimensions["image_width"] / dimensions["image_height"]
    figures.append(
        px.scatter(
            dimensions,
            x="image_width",
            y="image_height",
            color="category",
            hover_data=["object_id", "title"],
            title="Downloaded image dimensions",
        )
    )
    culture = completeness.loc[completeness["field"] == "culture"]
    spread = float(np.ptp(culture["completeness_percent"].to_numpy()))
    enough_groups = len(culture) == 4 and culture["total"].min() >= 100
    summary = {
        "generated_at_utc": utc_now(),
        "rows": len(frame),
        "manifest_sha256": digest(root / "data/processed/manifest.jsonl"),
        "category_counts": frame["category"].value_counts().to_dict(),
        "unique_artists_nonmissing": int(frame["artist"].nunique()),
        "unique_cultures_nonmissing": int(frame["culture"].nunique()),
        "valid_date_ranges": len(dates),
        "duplicate_object_ids": int(frame["object_id"].duplicated().sum()),
        "duplicate_pixel_hashes": int(frame["pixel_sha256"].duplicated().sum()),
        "hypothesis": (
            "Culture completeness differs by at least 20 percentage points across categories"
        ),
        "culture_completeness_spread_pp": spread,
        "hypothesis_status": ("descriptively_supported" if spread >= 20 else "not_supported")
        if enough_groups
        else "pilot_only_insufficient_category_counts",
        "scope": "Selected public-domain sample only; no population or causal inference",
    }
    write_json(output / "summary.json", summary)
    intro = (
        f"<h1>ArtGenome — Phase 1 EDA</h1><p>{len(frame)} validated artworks from "
        "The Metropolitan Museum of Art. Counts describe the selected sample. "
        "Blank catalog values remain missing; dates retain their source uncertainty. "
        "Medium charts use catalog strings, not inferred material labels.</p>"
        f"<p>Culture completeness spread: {spread:.1f} percentage points. "
        f"Assessment: {html.escape(summary['hypothesis_status'])}.</p>"
        '<p><a href="contact_sheet.jpg">Inspect actual artwork samples</a></p>'
    )
    chart_html = [
        figure.to_html(full_html=False, include_plotlyjs=True if index == 0 else False)
        for index, figure in enumerate(figures)
    ]
    (output / "index.html").write_text(
        '<!doctype html><html lang="en"><meta charset="utf-8"><title>ArtGenome EDA</title>'
        "<style>body{font-family:system-ui;max-width:1200px;"
        "margin:30px auto;padding:0 20px}</style>" + intro + "\n".join(chart_html) + "</html>",
        encoding="utf-8",
    )
    contact_sheet(root, frame, output / "contact_sheet.jpg")
    lines = [
        "# Phase 1 dataset report",
        "",
        f"Observed rows: **{len(frame)}**.",
        "",
        "| Category | Artworks |",
        "|---|---:|",
    ]
    lines += [f"| {name} | {count} |" for name, count in summary["category_counts"].items()]
    lines += [
        "",
        f"Culture completeness spread: **{spread:.1f} percentage points**.",
        f"Hypothesis assessment: `{summary['hypothesis_status']}`.",
        "",
        "This is a descriptive comparison, not a significance test or a museum-wide claim.",
        "See [interactive charts](index.html), [artwork samples](contact_sheet.jpg), and CSVs.",
        "",
        "Limitations: bounded search window; quota sampling; public-domain and image filters;",
        "exclusion of unsupported/missing classifications; catalog and digitization biases;",
        "uncertain dates; related editions and near-duplicates despite exact pixel checks.",
        "No models, predictions, retrieval scores, or historical relationships were evaluated.",
        "",
        "Source: [The Metropolitan Museum of Art](https://www.metmuseum.org/hubs/open-access).",
        "Object-level source URLs and credit lines are preserved in the manifest.",
        "",
    ]
    (output / "report.md").write_text("\n".join(lines), encoding="utf-8")
    return summary
