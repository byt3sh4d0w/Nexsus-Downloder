"""Render the README dashboard from the recorded benchmark data."""
import argparse
from html import escape
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "docs/performance-data.json"
OUTPUT = ROOT / "docs/assets/benchmark-utilization.svg"
README = ROOT / "README.md"
MARKER = r"(<!-- performance-summary:start -->\n).*?(\n<!-- performance-summary:end -->)"


def render(data):
    stabilization = data["stabilization"]
    history = [*data["history"], {"label": "Final stabilization", "utilization": stabilization["repeat_mean"]}]
    cases = data["comparison"]["cases"]
    counts = data["regression_counts"]
    target_y = 168 + 23 * len(history)
    scenarios_y = target_y + 46
    tests_y = scenarios_y + 81 + 33 * len(cases)
    resources_y = tests_y + 55 + 24 * len(counts)
    height = resources_y + 232
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="960" height="{height}" viewBox="0 0 960 {height}" role="img" aria-labelledby="title desc">',
             '<title id="title">Nexus Downloader development performance</title>',
             '<desc id="desc">Linux loopback utilization history, matched throughput, individual scenario utilization, test counts and measured overhead.</desc>',
             f'<rect width="960" height="{height}" rx="18" fill="#101a2b"/>']
    def text(x, y, content, size=15, color="#e4edf8"):
        parts.append(f'<text x="{x}" y="{y}" font-family="system-ui, sans-serif" font-size="{size}" fill="{color}">{escape(str(content))}</text>')

    def bar(x, y, width, color):
        parts.append(f'<rect x="{x}" y="{y}" width="{width:.1f}" height="9" rx="3" fill="{color}"/>')

    text(30, 47, "Development performance", 26)
    text(30, 73, data["measurements"], 14, "#a9bbd6")
    text(30, 111, "Utilization history", 19)
    text(30, 132, "Mean of scenario medians across separate benchmark runs", 13, "#a9bbd6")
    for i, row in enumerate(history):
        y = 159 + 23*i
        text(30, y, row["label"], 14)
        bar(234, y-9, row["utilization"]*4.6, "#64d9c7")
        text(726, y, f'{row["utilization"]:.2f}%', 14)
    sustained_low, sustained_high = stabilization["sustained_utilization"]
    text(30, target_y, f'Targets • {data["targets"][0]}% achieved / {data["targets"][1]}% optimization goal', 14, "#a9bbd6")
    text(516, target_y, f"{sustained_low}–{sustained_high}% of simulated caps in sustained profiles", 14, "#a9bbd6")

    top_speed = max(value for case in cases for value in case["mbps"])
    text(30, scenarios_y, "Matched throughput", 19)
    text(30, scenarios_y + 22, "Control → development, MB/s", 13, "#a9bbd6")
    text(516, scenarios_y, "Development utilization", 19)
    text(516, scenarios_y + 22, "Shared scenario uses its 4 MB/s ceiling", 13, "#a9bbd6")
    for i, case in enumerate(cases):
        y = scenarios_y + 50 + i * 33
        before, after = case["mbps"]
        text(30, y, case["name"], 14)
        bar(129, y-15, before/top_speed*186, "#8294ad")
        bar(129, y-3, after/top_speed*186, "#64d9c7")
        text(325, y, f"{before:.2f} → {after:.2f}", 13)
        text(516, y, case["name"], 14)
        bar(616, y-9, case["utilization"]*2.35, "#82a8ff")
        text(864, y, f'{case["utilization"]:.1f}%', 13)

    text(30, tests_y, "Verified regression counts", 19)
    max_count = max(entry["count"] for entry in counts)
    for i, entry in enumerate(counts):
        y = tests_y + 30 + i * 24
        text(30, y, entry["label"], 14)
        bar(234, y-9, entry["count"] / max_count * 460, "#64d9c7")
        text(726, y, entry["count"], 14)

    text(30, resources_y, "Six-path resource comparison", 19)
    text(30, resources_y + 25, "Control → development", 13, "#a9bbd6")
    for i, (title, key, fmt) in enumerate((
        ("CPU time, s", "cpu_seconds", ".3f"), ("Write-call wall time, ms", "write_wall_ms", ".1f"),
        ("Sustained peak RSS, MiB", "rss_mib", ".1f"),
    )):
        y = resources_y + 55 + i * 24
        text(30, y, title, 14)
        a, b = data["overhead"][key]
        text(300, y, f"{a:{fmt}} → {b:{fmt}}", 14)
    verified = stabilization["verified_transfers"]
    checks = stabilization["push_checks"] + stabilization["pull_request_checks"]
    archives = data["source_archive_verification"]
    files = archives["tracked_files"]
    text(30, height - 79, f"{verified}/{verified} stabilization transfers passed SHA-256   •   {checks}/{checks} hosted checks passed", 14, "#a9bbd6")
    text(30, height - 56, f'{archives["version"]} source archives matched {files}/{files} tracked files', 14, "#a9bbd6")
    text(30, height - 33, "Loopback measurements. CPU and RSS include the simulator.", 14, "#a9bbd6")
    return "\n".join([*parts, "</svg>", ""])


def render_readme(data, document):
    comparison = data["comparison"]
    count = data["regression_counts"][-1]["count"]
    stabilization = data["stabilization"]
    sustained_low, sustained_high = stabilization["sustained_utilization"]
    verified = stabilization["verified_transfers"]
    push, pr = stabilization["push_checks"], stabilization["pull_request_checks"]
    archives = data["source_archive_verification"]
    files = archives["tracked_files"]
    summary = (
        f'The best matched optimization milestone reached **{comparison["mean_candidate"]:.2f}% mean simulated utilization** '
        f'across six scenario medians, up from **{comparison["mean_control"]:.2f}%** in the matched control. '
        f'The final stabilization repeat averaged **{stabilization["repeat_mean"]:.2f}%**. Separate sustained tests reached '
        f'about **{sustained_low}–{sustained_high}%** of the simulated caps through the middle of the payload.\n\n'
        f'All **{comparison["verified_transfers"]}** transfers in the original matched comparison and **{verified}/{verified}** '
        f'subsequent stabilization transfers passed SHA-256. Phase 3 passed **{count} regression tests** with zero skips '
        f'and **{push + pr}/{push + pr} hosted checks** across its push and pull-request workflows. '
        f'Both {archives["version"]} source archives matched **{files}/{files} tracked files** at the release commit. '
        '[Benchmark report](PERFORMANCE_BENCHMARK.md#phase-3-stabilization) · [Verification report](FINAL_VERIFICATION_REPORT.md#v1060-publication-verification)'
    )
    rendered, replacements = re.subn(MARKER, lambda match: match[1] + summary + match[2], document, flags=re.S)
    if replacements != 1:
        raise ValueError("README performance summary markers are missing or duplicated")
    return rendered


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    data = json.loads(DATA.read_text(encoding="utf-8"))
    outputs = {OUTPUT: render(data), README: render_readme(data, README.read_text(encoding="utf-8"))}
    for path, contents in outputs.items():
        if args.check:
            if not path.exists() or path.read_text(encoding="utf-8") != contents:
                parser.exit(1, f"{path.relative_to(ROOT)} needs regeneration\n")
        elif not path.exists() or path.read_text(encoding="utf-8") != contents:
            path.write_text(contents, encoding="utf-8")


if __name__ == "__main__":
    main()
