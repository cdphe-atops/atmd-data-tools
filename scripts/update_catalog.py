"""Regenerate docs/catalog/explorer.md tables and map data from the ATMD manifest."""

from __future__ import annotations

import argparse
import json
import re
import sys
import tomllib
from pathlib import Path
from typing import Any

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_METADATA_PATH = REPO_ROOT / "docs" / "catalog" / "metadata.toml"
DEFAULT_EXPLORER_PATH = REPO_ROOT / "docs" / "catalog" / "explorer.md"
HIVE_SENTINEL = "__HIVE_DEFAULT_PARTITION__"
INLINE_PARAM_LIMIT = 6
COLOCATED_THRESHOLD_DEG = 0.001
COLOCATED_OFFSET_LON = 0.0007


def _load_manifest(manifest_path: Path | None) -> pd.DataFrame:
    """Load manifest rows either from a local CSV snapshot or live `atmd.search()`."""
    if manifest_path is not None:
        df = pd.read_csv(manifest_path, dtype=str, keep_default_na=False)
    else:
        import atmd_data_tools as atmd

        df = atmd.search(refresh=True)

    df = df.copy()
    for col in ("program", "asset", "monitoring_location", "parameter_codes"):
        if col not in df.columns:
            raise ValueError(f"Manifest is missing required column: {col!r}")
        df[col] = df[col].fillna("").astype(str).str.strip()
        df[col] = df[col].replace({HIVE_SENTINEL: ""})

    for col in ("min_latitude", "max_latitude", "min_longitude", "max_longitude"):
        df[col] = pd.to_numeric(df[col], errors="coerce")

    for col in ("min_sample_datetime", "max_sample_datetime"):
        df[col] = pd.to_datetime(df[col], utc=True, format="ISO8601", errors="coerce")

    return df


def _split_pipes(series: pd.Series) -> list[str]:
    """Return sorted unique non-empty tokens from a pipe-delimited string Series."""
    tokens: set[str] = set()
    for raw in series:
        for part in str(raw).split("|"):
            cleaned = part.strip()
            if cleaned and cleaned != HIVE_SENTINEL:
                tokens.add(cleaned)
    return sorted(tokens)


def _format_date_span(min_dt: pd.Timestamp, max_dt: pd.Timestamp) -> str:
    """Format a UTC timestamp span as `YYYY-MM` or `YYYY-MM to YYYY-MM`."""
    if pd.isna(min_dt) or pd.isna(max_dt):
        return "-"
    start = min_dt.strftime("%Y-%m")
    end = max_dt.strftime("%Y-%m")
    return start if start == end else f"{start} to {end}"


def _md_cell(text: str) -> str:
    """Escape pipe characters and newlines so values render safely in Markdown tables."""
    return " ".join(str(text).splitlines()).replace("|", r"\|")


def _code_cell(code: str) -> str:
    """Format a filter value for display in the first table column."""
    return f'`"{_md_cell(code)}"`' if code else "`None`"


def _format_param_summary(
    param_codes: list[str],
    asset_meta: dict[str, Any],
    param_names: dict[str, str],
) -> str:
    """Summarize strictly the parameters currently published in the manifest."""
    if not param_codes:
        return "-"

    if len(param_codes) <= INLINE_PARAM_LIMIT:
        items = [f"{param_names[c]} (`{c}`)" if c in param_names else f"`{c}`" for c in param_codes]
        return ", ".join(items)

    group = str(asset_meta.get("pollutant_group", "Multiple parameters")).strip()
    notable_cfg = [str(c) for c in asset_meta.get("notable_parameters", [])]
    present_set = set(param_codes)
    chosen = [c for c in notable_cfg if c in present_set]
    if not chosen:
        chosen = [c for c in param_codes if c in param_names][:3] or param_codes[:3]

    examples = ", ".join(
        f"{param_names[c]} `{c}`" if c in param_names else f"`{c}`" for c in chosen[:4]
    )
    return f"{group}: {len(param_codes)} parameters (e.g., {examples})"


def _infer_location_category(
    code: str,
    programs: list[str],
    assets: list[str],
    lat_span: float,
    lon_span: float,
) -> str:
    """Infer a sensible default tab category for a newly published location."""
    if not code or code == "special-deployment" or "OMM" in programs:
        return "campaign"
    if "MAT" in programs and ({"cat", "emu"} & set(assets)):
        return "hb21_route"
    if lat_span <= 0.002 and lon_span <= 0.002:
        return "fixed"
    return "campaign"


def _build_locations(
    df: pd.DataFrame,
    meta: dict[str, Any],
    warnings: list[str],
) -> list[dict[str, Any]]:
    """Aggregate location metadata, date spans, and coordinates from the manifest."""
    loc_meta_map: dict[str, Any] = meta.get("locations", {})
    asset_meta_map: dict[str, Any] = meta.get("assets", {})
    param_names: dict[str, str] = meta.get("parameters", {})

    records: list[dict[str, Any]] = []
    for raw_code, sub in df.groupby("monitoring_location", sort=True):
        code = str(raw_code)
        programs = _split_pipes(sub["program"])
        assets = sorted(a for a in sub["asset"].unique() if a)
        params = _split_pipes(sub["parameter_codes"])
        date_span = _format_date_span(
            sub["min_sample_datetime"].min(),
            sub["max_sample_datetime"].max(),
        )

        min_lat = float(sub["min_latitude"].min())
        max_lat = float(sub["max_latitude"].max())
        min_lon = float(sub["min_longitude"].min())
        max_lon = float(sub["max_longitude"].max())
        has_coords = not any(pd.isna(v) for v in (min_lat, max_lat, min_lon, max_lon))

        lat_span = (max_lat - min_lat) if has_coords else 0.0
        lon_span = (max_lon - min_lon) if has_coords else 0.0
        center_lat = round((min_lat + max_lat) / 2, 4) if has_coords else None
        center_lon = round((min_lon + max_lon) / 2, 4) if has_coords else None

        cfg = loc_meta_map.get(code)
        if cfg is None and code:
            warnings.append(
                f"Unconfigured monitoring_location {code!r} - using inferred defaults. "
                f"Add [locations.{code}] to docs/catalog/metadata.toml."
            )
        cfg = cfg or {}

        category = str(
            cfg.get("category")
            or _infer_location_category(code, programs, assets, lat_span, lon_span)
        )
        default_name = code.replace("-", " ").title() if code else "Unassigned Mobile Campaign"
        name = str(cfg.get("name", default_name))
        county = str(cfg.get("county", "-"))
        default_map = "none" if not code else ("pin" if category == "fixed" else "area")
        map_display = str(cfg.get("map_display", default_map))
        if not has_coords:
            map_display = "none"

        asset_labels = [str(asset_meta_map.get(a, {}).get("label", a)) for a in assets]
        mapped_params = [param_names[p] for p in params if p in param_names]
        search_tokens = " ".join(
            [
                code or "none unassigned",
                name,
                county,
                category,
                *programs,
                *assets,
                *asset_labels,
                *params,
                *mapped_params,
            ]
        ).lower()

        records.append(
            {
                "code": code,
                "name": name,
                "county": county,
                "category": category,
                "map_display": map_display,
                "programs": programs,
                "assets": assets,
                "date_coverage": date_span,
                "lat": center_lat,
                "lon": center_lon,
                "plot_lat": center_lat,
                "plot_lon": center_lon,
                "bbox": (
                    [
                        round(min_lon, 4),
                        round(min_lat, 4),
                        round(max_lon, 4),
                        round(max_lat, 4),
                    ]
                    if has_coords
                    else None
                ),
                "colocated_with": [],
                "search": search_tokens,
            }
        )

    # Slightly offset colocated map pins (e.g., adams and adco at Birch St) so both
    # markers remain clickable when zoomed in, and cross-reference them for popups.
    plotted = [r for r in records if r["map_display"] != "none" and r["lat"] is not None]
    for i, rec_a in enumerate(plotted):
        for rec_b in plotted[i + 1 :]:
            d_lat = abs(rec_a["lat"] - rec_b["lat"])
            d_lon = abs(rec_a["lon"] - rec_b["lon"])
            if d_lat < COLOCATED_THRESHOLD_DEG and d_lon < COLOCATED_THRESHOLD_DEG:
                rec_a["colocated_with"].append(rec_b["code"])
                rec_b["colocated_with"].append(rec_a["code"])
                rec_a["plot_lon"] = round(rec_a["lon"] - COLOCATED_OFFSET_LON, 5)
                rec_b["plot_lon"] = round(rec_b["lon"] + COLOCATED_OFFSET_LON, 5)

    return records


def _build_assets(
    df: pd.DataFrame,
    locations_by_code: dict[str, dict[str, Any]],
    meta: dict[str, Any],
    warnings: list[str],
) -> list[dict[str, Any]]:
    """Aggregate asset summaries, active locations, and published parameter lists."""
    asset_meta_map: dict[str, Any] = meta.get("assets", {})
    param_names: dict[str, str] = meta.get("parameters", {})

    records: list[dict[str, Any]] = []
    for raw_code, sub in df.groupby("asset", sort=True):
        code = str(raw_code)
        if not code:
            continue

        cfg = asset_meta_map.get(code)
        if cfg is None:
            warnings.append(
                f"Unconfigured asset {code!r} - using inferred defaults. "
                f"Add [assets.{code}] to docs/catalog/metadata.toml."
            )
        cfg = cfg or {}

        programs = _split_pipes(sub["program"])
        locs = sorted(loc for loc in sub["monitoring_location"].unique() if loc)
        params = _split_pipes(sub["parameter_codes"])
        date_span = _format_date_span(
            sub["min_sample_datetime"].min(),
            sub["max_sample_datetime"].max(),
        )

        label = str(cfg.get("label", code))
        sampling = str(cfg.get("sampling", "-"))
        order = int(cfg.get("order", 100))
        param_summary = _format_param_summary(params, cfg, param_names)

        loc_names = [
            f"{locations_by_code[loc]['name']} {locations_by_code[loc]['county']}"
            for loc in locs
            if loc in locations_by_code
        ]
        mapped_params = [param_names[p] for p in params if p in param_names]
        search_tokens = " ".join(
            [
                code,
                label,
                str(cfg.get("pollutant_group", "")),
                sampling,
                *programs,
                *locs,
                *loc_names,
                *params,
                *mapped_params,
            ]
        ).lower()

        records.append(
            {
                "code": code,
                "order": order,
                "programs": programs,
                "label": label,
                "param_summary": param_summary,
                "sampling": sampling,
                "locations": locs,
                "date_coverage": date_span,
                "search": search_tokens,
            }
        )

    records.sort(key=lambda r: (r["order"], r["code"]))
    return records


def _render_locations_tabs(locations: list[dict[str, Any]]) -> str:
    """Render the three Monitoring Locations & Mobile Routes content tabs."""
    fixed = [r for r in locations if r["category"] == "fixed"]
    routes = [r for r in locations if r["category"] == "hb21_route"]
    campaigns = [r for r in locations if r["category"] == "campaign"]

    fixed_hdr = (
        "    | `monitoring_location` | Site / City | County "
        "| Latitude, Longitude | Published Assets | Date Coverage |"
    )
    fixed_sep = (
        "    | --------------------- | ----------- | ------ "
        "| ------------------- | ---------------- | ------------- |"
    )
    route_hdr = (
        "    | `monitoring_location` | Route / Corridor | County "
        "| Route Bounding Box (`min_lon, min_lat, max_lon, max_lat`) "
        "| Published Assets | Date Coverage |"
    )
    route_sep = (
        "    | --------------------- | ---------------- | ------ "
        "| --------------------------------------------------------- "
        "| ---------------- | ------------- |"
    )
    camp_hdr = (
        "    | `monitoring_location` | Campaign / Survey Area | County "
        "| Bounding Box (`min_lon, min_lat, max_lon, max_lat`) "
        "| Published Assets | Date Coverage |"
    )
    camp_sep = (
        "    | --------------------- | ---------------------- | ------ "
        "| --------------------------------------------------- "
        "| ---------------- | ------------- |"
    )

    lines: list[str] = [
        "<!-- prettier-ignore-start -->",
        '=== "Fixed Monitoring Sites"',
        "",
        '    Pass any code in the first column as `monitoring_location="..."`:',
        "",
        fixed_hdr,
        fixed_sep,
    ]
    for rec in fixed:
        coords = f"`{rec['lat']:.4f}, {rec['lon']:.4f}`" if rec["lat"] is not None else "-"
        assets_md = ", ".join(f"`{_md_cell(a)}`" for a in rec["assets"]) or "-"
        lines.append(
            f"    | {_code_cell(rec['code'])} | {_md_cell(rec['name'])} "
            f"| {_md_cell(rec['county'])} | {coords} | {assets_md} "
            f"| `{rec['date_coverage']}` |"
        )
    lines.append("")

    # Tab 2: HB21-1189 Mobile Monitoring
    lines.extend(
        [
            '=== "HB21-1189 Mobile Monitoring"',
            "",
            "    Under Colorado HB21-1189, CDPHE's CAT and EMU mobile laboratories drive recurring",
            "    3-4 hour road-sampling routes (~30 mobile route drives per quarter split evenly",
            "    across 3 consistent corridors), targeting Hydrogen Cyanide (`42607`), Hydrogen",
            "    Sulfide (`42402`), and Benzene (`45201`).",
            "",
        ]
    )
    if routes:
        lines.extend(
            [
                '    Pass any route code below as `monitoring_location="..."`:',
                "",
                route_hdr,
                route_sep,
            ]
        )
        for rec in routes:
            bbox = rec["bbox"]
            bbox_md = (
                f"`({bbox[0]:.4f}, {bbox[1]:.4f}, {bbox[2]:.4f}, {bbox[3]:.4f})`" if bbox else "-"
            )
            assets_md = ", ".join(f"`{_md_cell(a)}`" for a in rec["assets"]) or "-"
            lines.append(
                f"    | {_code_cell(rec['code'])} | {_md_cell(rec['name'])} "
                f"| {_md_cell(rec['county'])} | {bbox_md} | {assets_md} "
                f"| `{rec['date_coverage']}` |"
            )
    else:
        lines.extend(
            [
                '    !!! info "Route Backfill in Progress"',
                '        Named HB21-1189 mobile route slices (such as `"suncor"` and',
                '        `"collins-aerospace"`) are currently being backfilled into ATMD and will',
                "        appear in this table and on the map automatically once published.",
                "        Currently published CAT and EMU special-study drives can be queried today",
                '        via `asset=["cat", "emu"]`, `monitoring_location="special-deployment"`,',
                "        or a geographic bounding box (`bbox`).",
            ]
        )
    lines.append("")

    # Tab 3: Targeted Campaigns
    lines.extend(
        [
            '=== "Targeted Campaigns"',
            "",
            "    Targeted community deployments and OGHIR oil-and-gas investigations. Pass a",
            "    `monitoring_location` code below or filter any study area spatially with `bbox`:",
            "",
            camp_hdr,
            camp_sep,
        ]
    )
    for rec in campaigns:
        bbox = rec["bbox"]
        bbox_md = f"`({bbox[0]:.4f}, {bbox[1]:.4f}, {bbox[2]:.4f}, {bbox[3]:.4f})`" if bbox else "-"
        assets_md = ", ".join(f"`{_md_cell(a)}`" for a in rec["assets"]) or "-"
        lines.append(
            f"    | {_code_cell(rec['code'])} | {_md_cell(rec['name'])} "
            f"| {_md_cell(rec['county'])} | {bbox_md} | {assets_md} "
            f"| `{rec['date_coverage']}` |"
        )
    lines.extend(
        [
            "",
            "    *Note: If a mobile dataset is published without an assigned location code, its*",
            "    *`monitoring_location` appears as `None` / `NaN` in `pandas` (discoverable via*",
            '    *`atmd.search(program=["MAT", "OMM"])` or `atmd.search(bbox=...)`).*',
            "<!-- prettier-ignore-end -->",
        ]
    )
    return "\n".join(lines)


def _render_assets_table(assets: list[dict[str, Any]]) -> str:
    """Render the Instrument Suites & Mobile Platforms Markdown table."""
    hdr = (
        "| `asset` Code | Program | Suite / Platform | Currently Published Parameters "
        "| Sampling & Time Resolution | Active Locations | Date Coverage |"
    )
    sep = (
        "| ------------ | ------- | ---------------- | ------------------------------ "
        "| -------------------------- | ---------------- | ------------- |"
    )
    lines = [hdr, sep]
    for rec in assets:
        progs_md = ", ".join(f"`{_md_cell(p)}`" for p in rec["programs"]) or "-"
        locs_md = (
            ", ".join(f"`{_md_cell(loc)}`" for loc in rec["locations"]) or "*(mobile / unassigned)*"
        )
        lines.append(
            f"| {_code_cell(rec['code'])} | {progs_md} | {_md_cell(rec['label'])} "
            f"| {_md_cell(rec['param_summary'])} | {_md_cell(rec['sampling'])} "
            f"| {locs_md} | `{rec['date_coverage']}` |"
        )
    return "\n".join(lines)


def _render_map_data(
    assets: list[dict[str, Any]],
    locations: list[dict[str, Any]],
) -> str:
    """Serialize JSON search and map coordinates for docs/javascripts/catalog.js."""
    payload = {
        "assets": {rec["code"]: {"search": rec["search"]} for rec in assets},
        "locations": locations,
    }
    encoded = json.dumps(payload, ensure_ascii=False, indent=2)
    return (
        "<!-- prettier-ignore-start -->\n"
        f'<script type="application/json" id="atmd-catalog-data">\n{encoded}\n</script>\n'
        "<!-- prettier-ignore-end -->"
    )


def _replace_section(content: str, marker: str, replacement: str) -> str:
    """Replace content between `<!-- BEGIN GENERATED: MARKER -->` comment pairs."""
    begin = f"<!-- BEGIN GENERATED: {marker} -->"
    end = f"<!-- END GENERATED: {marker} -->"
    pattern = re.compile(re.escape(begin) + r".*?" + re.escape(end), re.DOTALL)
    if not pattern.search(content):
        raise ValueError(f"Missing generated section markers for {marker!r} in explorer.md")
    block = f"{begin}\n{replacement}\n{end}"
    return pattern.sub(lambda _m: block, content, count=1)


def update_explorer(
    *,
    manifest_path: Path | None = None,
    metadata_path: Path = DEFAULT_METADATA_PATH,
    explorer_path: Path = DEFAULT_EXPLORER_PATH,
    check: bool = False,
) -> int:
    """Update (or check) docs/catalog/explorer.md from metadata.toml and the manifest."""
    with metadata_path.open("rb") as fh:
        meta = tomllib.load(fh)

    df = _load_manifest(manifest_path)
    warnings: list[str] = []

    locations = _build_locations(df, meta, warnings)
    locations_by_code = {rec["code"]: rec for rec in locations}
    assets = _build_assets(df, locations_by_code, meta, warnings)

    for msg in warnings:
        print(f"[update-catalog] WARNING: {msg}", file=sys.stderr)

    original = explorer_path.read_text(encoding="utf-8")
    updated = original
    updated = _replace_section(updated, "MAP_DATA", _render_map_data(assets, locations))
    updated = _replace_section(updated, "LOCATIONS_TABS", _render_locations_tabs(locations))
    updated = _replace_section(updated, "ASSETS_TABLE", _render_assets_table(assets))

    if check:
        if updated != original:
            print(
                f"[update-catalog] {explorer_path} is out of date. Run `pixi run update-catalog`.",
                file=sys.stderr,
            )
            return 1
        print(f"[update-catalog] {explorer_path} is up to date.")
        return 0

    explorer_path.write_text(updated, encoding="utf-8")
    print(
        f"[update-catalog] Updated {explorer_path} "
        f"({len(assets)} assets, {len(locations)} locations)."
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Update docs/catalog/explorer.md from aqdx3_manifest.csv or live S3."
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=None,
        help="Optional local CSV path (aqdx3_manifest.csv or saved atmd.search() CSV).",
    )
    parser.add_argument(
        "--metadata",
        type=Path,
        default=DEFAULT_METADATA_PATH,
        help="Path to docs/catalog/metadata.toml.",
    )
    parser.add_argument(
        "--explorer",
        type=Path,
        default=DEFAULT_EXPLORER_PATH,
        help="Path to docs/catalog/explorer.md.",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Exit non-zero if explorer.md would change instead of writing.",
    )
    args = parser.parse_args(argv)
    return update_explorer(
        manifest_path=args.manifest,
        metadata_path=args.metadata,
        explorer_path=args.explorer,
        check=args.check,
    )


if __name__ == "__main__":
    raise SystemExit(main())
