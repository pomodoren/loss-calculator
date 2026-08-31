#!/usr/bin/env bash
#
# Run one or more exposure-share SQLite databases through the scenario pipeline,
# without touching any tracked catalogue or run registry:
#
#   1. utils/prepare_country_scenario.py  SQLite -> exposure.csv, taxonomy_mapping.csv,
#      asset_vulnerability.csv and one synthetic ground_motion_mw<m>.csv per magnitude
#   2. utils/check_data_sources.py         advisory validation of the calculator inputs
#   3. main.py buildingloss                structural loss per magnitude
#   4. utils/summarize_country_loss.py     one reference_summary.txt per database
#
# Usage:  utils/run_scenarios.sh <DIR>
#
#   <DIR> is auto-detected as either:
#     * a single scenario folder that holds data/exposure.sqlite (plus a
#       vulnerability XML under data/) -> outputs go to <DIR>/outputs/
#     * a batch folder that holds one or more *.sqlite files directly -> each is
#       run and its outputs written to <DIR>/<name>/, where <name> is the ISO3
#       token of "<batch>.<ISO3>.sqlite" when present, else the file stem.
#
# Environment overrides:
#   PYTHON        interpreter (default: .venv/bin/python, else python3)
#   MAGNITUDES    space-separated moment magnitudes (default: "6 7 8")
#   VULNERABILITY vulnerability model XML. Default: <DIR>/data/vulnerability_structural.xml
#                 for a single scenario; the first *.xml found under <DIR> for a
#                 batch; else data/andorra/vulnerability/vulnerability_structural.xml
#   EPICENTER_LON / EPICENTER_LAT  epicentre in decimal degrees (must be given
#                 together; default: centre of the padded exposure bounding box)
#   ISO3          override the entities.iso_3166 filter (single-scenario runs)
#   ONLY          space-separated allow-list of <name> tokens (batch runs)

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

DIR="${1:-${DIR:-}}"
if [[ -z "$DIR" ]]; then
    echo "usage: $0 <scenario-or-batch-directory>" >&2
    exit 2
fi
DIR="${DIR%/}"
if [[ ! -d "$DIR" ]]; then
    echo "error: not a directory: $DIR" >&2
    exit 2
fi

if [[ -n "${PYTHON:-}" ]]; then
    PY="$PYTHON"
elif [[ -x "$ROOT/.venv/bin/python" ]]; then
    PY="$ROOT/.venv/bin/python"
else
    PY="python3"
fi

MAGNITUDES="${MAGNITUDES:-6 7 8}"
ONLY="${ONLY:-}"

if [[ -n "${EPICENTER_LON:-}" || -n "${EPICENTER_LAT:-}" ]]; then
    if [[ -z "${EPICENTER_LON:-}" || -z "${EPICENTER_LAT:-}" ]]; then
        echo "error: set EPICENTER_LON and EPICENTER_LAT together" >&2
        exit 2
    fi
    epicentre_args=(--epicenter-lon "$EPICENTER_LON" --epicenter-lat "$EPICENTER_LAT")
else
    epicentre_args=()
fi

# ---- detect layout -----------------------------------------------------------
single_db="$DIR/data/exposure.sqlite"
declare -a databases outdirs labels
if [[ -f "$single_db" ]]; then
    mode="single"
    databases=("$single_db")
    outdirs=("$DIR/outputs")
    labels=("$(basename "$DIR")")
    default_vuln="$DIR/data/vulnerability_structural.xml"
else
    mode="batch"
    shopt -s nullglob
    found=("$DIR"/*.sqlite)
    shopt -u nullglob
    if [[ ${#found[@]} -eq 0 ]]; then
        echo "error: $DIR has neither data/exposure.sqlite nor any *.sqlite files" >&2
        exit 2
    fi
    for db in "${found[@]}"; do
        stem="$(basename "$db" .sqlite)"     # e.g. eu-micro.MCO
        token="${stem##*.}"                  # e.g. MCO  (or the whole stem)
        [[ "$token" =~ ^[A-Za-z]{3}$ ]] || token="$stem"
        databases+=("$db")
        outdirs+=("$DIR/$token")
        labels+=("$token")
    done
    default_vuln=""
    if [[ -z "${VULNERABILITY:-}" ]]; then
        default_vuln="$(find "$DIR" -maxdepth 3 -name '*.xml' -print -quit 2>/dev/null || true)"
        [[ -n "$default_vuln" ]] || default_vuln="data/andorra/vulnerability/vulnerability_structural.xml"
    fi
fi
VULNERABILITY="${VULNERABILITY:-$default_vuln}"

if [[ ! -f "$VULNERABILITY" ]]; then
    echo "error: vulnerability model not found: $VULNERABILITY" >&2
    echo "       set VULNERABILITY=<path to an OpenQuake NRML vulnerability XML>" >&2
    exit 1
fi

echo "root:          $ROOT"
echo "directory:     $DIR  (${mode})"
echo "vulnerability: $VULNERABILITY"
echo "magnitudes:    $MAGNITUDES"

db_iso3() {
    "$PY" - "$1" <<'PY'
import sqlite3, sys
con = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
row = con.execute(
    "SELECT iso_3166 FROM entities WHERE iso_3166 IS NOT NULL "
    "GROUP BY iso_3166 ORDER BY count(*) DESC LIMIT 1"
).fetchone()
print(row[0] if row else "XXX")
PY
}

summary_rows=()

for i in "${!databases[@]}"; do
    database="${databases[$i]}"
    out="${outdirs[$i]}"
    label="${labels[$i]}"

    if [[ -n "$ONLY" && " $ONLY " != *" $label "* ]]; then
        echo "== skipping $label (not in ONLY='$ONLY')"
        continue
    fi

    if [[ "$mode" == "single" && -n "${ISO3:-}" ]]; then
        iso3="$ISO3"
    else
        iso3="$(db_iso3 "$database")"
    fi

    mkdir -p "$out"
    echo
    echo "=== $label (${iso3}) — $database ==="

    "$PY" utils/prepare_country_scenario.py \
        --database "$database" \
        --vulnerability "$VULNERABILITY" \
        --iso3 "$iso3" \
        --output-directory "$out" \
        --magnitude $MAGNITUDES \
        "${epicentre_args[@]}"

    for mw in $MAGNITUDES; do
        ground_motion="$out/ground_motion_mw${mw}.csv"
        result="$out/structural_loss_mw${mw}.csv"

        if ! "$PY" utils/check_data_sources.py \
            --exposure "$out/exposure.csv" \
            --ground-motion "$ground_motion" \
            --resistance "$VULNERABILITY" \
            --taxonomy-map "$out/taxonomy_mapping.csv"; then
            echo "  warning: check_data_sources reported issues for $label Mw ${mw}; continuing" >&2
        fi

        rm -f "$result"
        "$PY" main.py buildingloss \
            -e "$out/exposure.csv" \
            -g "$ground_motion" \
            -r "$VULNERABILITY" \
            -t "$out/taxonomy_mapping.csv" \
            -o "$result" \
            -S "scenario_${label,,}_mw${mw}_synthetic" \
            -z "${iso3}_M${mw}_synthetic,earthquake"
    done

    summary="$out/reference_summary.txt"
    {
        echo "# ${label} synthetic structural-loss scenarios"
        echo "# Deterministic synthetic ground-motion fields; illustrative, not calibrated."
        echo
        for mw in $MAGNITUDES; do
            echo "## Mw ${mw}"
            "$PY" utils/summarize_country_loss.py "$out/structural_loss_mw${mw}.csv"
            echo
        done
    } > "$summary"

    echo "--- $label summary ---"
    cat "$summary"

    loss_line="$(grep 'Scenario structural loss' "$summary" | tail -1 || true)"
    summary_rows+=("$(printf '%-12s %-4s %s' "$label" "$iso3" "${loss_line:-no result}")")
done

echo
echo "=== done ==="
printf '%s\n' "${summary_rows[@]}"
echo "outputs: ${outdirs[*]}"
