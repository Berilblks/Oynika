"""Summarize strict responsive matrix evidence; never changes app sources."""

import collections
import argparse
import csv
import json
from pathlib import Path


def main():
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', default='build/responsive_phase_a')
    parser.add_argument('--baseline')
    args = parser.parse_args()
    output = root / args.input
    measurements = []
    screens = []
    for path in sorted(output.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        if "results" not in data:
            continue
        rows = data["results"]
        measurements.extend(rows)
        screens.append({"screen": path.stem, "cases": len(rows),
                        "passed": sum(r["passed"] for r in rows),
                        "failed": sum(not r["passed"] for r in rows)})
    kinds = collections.Counter(i["kind"] for row in measurements for i in row["issues"])
    dimensions = {}
    for index, label in enumerate(("size", "scale", "theme", "platform")):
        counts = collections.defaultdict(lambda: {"passed": 0, "failed": 0})
        for row in measurements:
            value = row["case"].split("/")[index]
            counts[value]["passed" if row["passed"] else "failed"] += 1
        dimensions[label] = dict(counts)
    summary = {"measurement_count": len(measurements),
               "passed": sum(r["passed"] for r in measurements),
               "failed": sum(not r["passed"] for r in measurements),
               "screen_count": len(screens), "screens": screens,
               "issue_occurrences": dict(kinds), "dimensions": dimensions,
               "note": "Counts are measured screen/case combinations, not Dart test counts. "
                       "A measurement can contain several issues. See runner logs for test outcomes."}
    (output / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    if args.baseline:
        previous = {}
        for path in (root / args.baseline).glob('*.json'):
            for row in json.loads(path.read_text(encoding='utf-8')).get('results', []):
                previous[(row['screen'], row['case'])] = row
        current = {(r['screen'], r['case']): r for r in measurements}
        missing = sorted(set(previous) - set(current))
        added = sorted(set(current) - set(previous))
        comparison = {'baseline_count': len(previous), 'current_count': len(current),
                      'missing': missing, 'added': added,
                      'new_failures': [], 'resolved': [], 'existing_failures': [],
                      'changed_issue_kinds': []}
        for key in sorted(set(previous) & set(current)):
            old, new = previous[key], current[key]
            if old['passed'] and not new['passed']: comparison['new_failures'].append(key)
            elif not old['passed'] and new['passed']: comparison['resolved'].append(key)
            elif not old['passed'] and not new['passed']: comparison['existing_failures'].append(key)
            if {i['kind'] for i in old['issues']} != {i['kind'] for i in new['issues']}:
                comparison['changed_issue_kinds'].append(key)
        (output / 'comparison.json').write_text(json.dumps(comparison, ensure_ascii=False, indent=2), encoding='utf-8')
        print('COMPARISON',json.dumps({k: len(v) if isinstance(v,list) else v for k,v in comparison.items()}))
    with (output / "combinations.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["screen", "case", "passed", "issue_kinds", "details"])
        for row in measurements:
            writer.writerow([row["screen"], row["case"], row["passed"],
                             ";".join(sorted({i["kind"] for i in row["issues"]})),
                             json.dumps(row["issues"], ensure_ascii=False)])
    lines = ["| Ekran | Kombinasyon | Başarılı | Başarısız |",
             "|---|---:|---:|---:|"]
    lines.extend(f"| {s['screen']} | {s['cases']} | {s['passed']} | {s['failed']} |" for s in screens)
    (output / "screen_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({k: summary[k] for k in
                      ("screen_count", "measurement_count", "passed", "failed", "issue_occurrences")},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
