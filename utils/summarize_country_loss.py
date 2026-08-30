#!/usr/bin/env python3
"""Summarize a country structural-loss result CSV produced by the loss calculator.

Reads a ``buildingloss`` result CSV (with the leading ``# key: value`` comment
lines the calculator writes) and prints portfolio totals. Used by
``utils/run_country_examples.py`` to refresh each example's
``outputs/reference_summary.txt``.
"""

import argparse
import sys

import pandas as pd


def summarize_metrics(result_path):
    """Portfolio totals for one ``buildingloss`` result CSV as raw numbers.

    Returns a dict with ``entity_function_results`` (int),
    ``exposed_structural_value``, ``scenario_structural_loss`` and
    ``portfolio_loss_ratio`` (the loss / exposed fraction). This is the single
    place the result CSV is read; :func:`summarize` and the run registry both
    format from here.
    """
    results = pd.read_csv(result_path, comment="#")
    exposed_value = float(results["structural"].sum())
    loss = float(results["loss_value"].sum())
    ratio = loss / exposed_value if exposed_value else float("nan")
    return {
        "entity_function_results": int(len(results)),
        "exposed_structural_value": exposed_value,
        "scenario_structural_loss": loss,
        "portfolio_loss_ratio": ratio,
    }


def format_metrics(metrics):
    """The four human-readable summary lines for a :func:`summarize_metrics` dict."""
    return [
        f"Entity/function results: {metrics['entity_function_results']:,}",
        f"Exposed structural value: {metrics['exposed_structural_value']:,.2f}",
        f"Scenario structural loss: {metrics['scenario_structural_loss']:,.2f}",
        f"Portfolio loss ratio: {metrics['portfolio_loss_ratio']:.4%}",
    ]


def summarize(result_path):
    return format_metrics(summarize_metrics(result_path))


def _report(title, sections, note=None):
    """``sections`` is an iterable of ``(label, [line, ...])`` pairs."""
    lines = [
        f"# {title}",
        f"# {note or 'Deterministic synthetic ground-motion fields; illustrative, not calibrated.'}",
        "",
    ]
    for label, body in sections:
        lines.append(f"## {label}")
        lines.extend(body)
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def combined_report(title, entries, note=None):
    """Build a multi-scenario summary.

    ``entries`` is an iterable of ``(label, result_csv_path)`` pairs; each becomes
    a ``## <label>`` section holding the :func:`summarize` block for that result.
    """
    return _report(title, ((label, summarize(path)) for label, path in entries), note)


_SUMMARY_KEYS = {
    "Entity/function results": ("entity_function_results", lambda v: int(float(v))),
    "Exposed structural value": ("exposed_structural_value", float),
    "Scenario structural loss": ("scenario_structural_loss", float),
    "Portfolio loss ratio": ("portfolio_loss_ratio", lambda v: float(v) / 100.0),
}


def parse_reference_summary(text):
    """Parse a ``reference_summary.txt`` back into ``{magnitude: metrics_dict}``.

    Handles the normal ``## Mw <m>`` multi-section layout that
    :func:`combined_report` writes. A bare, section-less summary (an older
    single-run file) yields ``{}`` because its magnitude is unrecoverable.
    Magnitudes are the string keys ``"6"``, ``"7"`` ... ; each value matches
    :func:`summarize_metrics`.
    """
    sections = {}
    current = None
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if line.startswith("## "):
            label = line[3:].strip()
            current = label[3:].strip() if label.lower().startswith("mw ") else label
            sections[current] = {}
        elif current and ":" in line and not line.startswith("#"):
            key, _, value = line.partition(":")
            mapping = _SUMMARY_KEYS.get(key.strip())
            if mapping:
                name, cast = mapping
                sections[current][name] = cast(value.strip().rstrip("%").replace(",", ""))
    return {key: value for key, value in sections.items() if len(value) == len(_SUMMARY_KEYS)}


def combined_report_from_metrics(title, entries, note=None):
    """Like :func:`combined_report` but from already-computed metric dicts.

    ``entries`` is an iterable of ``(label, metrics_dict)`` pairs. Lets a caller
    that already ran :func:`summarize_metrics` (e.g. to fill the run registry)
    build the same text without reading each result CSV a second time.
    """
    return _report(title, ((label, format_metrics(m)) for label, m in entries), note)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("result", help="Path to a buildingloss result CSV")
    parser.add_argument(
        "-o",
        "--output",
        help="Write the summary to this file instead of stdout",
    )
    args = parser.parse_args()

    lines = summarize(args.result)
    text = "\n".join(lines) + "\n"
    if args.output:
        with open(args.output, "w", encoding="utf-8") as handle:
            handle.write(text)
    else:
        sys.stdout.write(text)


if __name__ == "__main__":
    main()
