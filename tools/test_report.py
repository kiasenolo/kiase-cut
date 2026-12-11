"""Put the JSON results of several tools/run_tests.py runs (the CI shards) together into one summary.

    python tools/test_report.py results-*.json [--expect N] [--summary FILE]

Exit code 1 when a file failed or hung (and is not in tests/known_failing.txt), or when fewer than N results came
(a shard that was cancelled or timed out wrote none)."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run_tests  # noqa: E402


def main(argv):
    argv, expect = run_tests.take(argv, "--expect")
    argv, summary = run_tests.take(argv, "--summary")
    results, walls = [], []
    for path in argv:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        results += data["results"]
        walls.append(data.get("wall", 0))
    import glob
    names = [os.path.basename(f)[:-3] for f in glob.glob(os.path.join(run_tests.TESTS, "test_*.py"))]
    skip = run_tests.read_list(run_tests.CI_SKIP)
    skipped = {n: skip[n] for n in names if n in skip}
    missing = sorted(set(names) - set(skipped) - {r["name"] for r in results})
    text = run_tests.summary_markdown(results, skipped)
    if walls:
        text += f"\n最慢的一份花了 {max(walls) / 60:.1f} 分鐘（{len(walls)} 份同時跑）。\n"
    if expect and len(argv) < int(expect):
        text += f"\n## ❌ 只收到 {len(argv)} / {expect} 份結果：有一份被取消或逾時了，請看那一份的紀錄。\n"
    if missing:
        text += "\n## ❌ 沒有結果的測試檔\n\n" + "\n".join(f"- `{n}`" for n in missing) + "\n"
    print(text)
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write(text + "\n")
    bad = [r for r in results if r["status"] in run_tests.BAD]
    return 1 if bad or missing or (expect and len(argv) < int(expect)) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
