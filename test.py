import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TESTER_DIR = ROOT / "redis-tester"
TESTER_BIN = TESTER_DIR / "tester.exe"


def ensure_tester_built():
    if not TESTER_BIN.exists():
        print("Building redis-tester (one-time)...")
        subprocess.run(
            ["go", "build", "-o", str(TESTER_BIN), "./cmd/tester"],
            cwd=TESTER_DIR,
            check=True,
        )


def parse_stages():
    text = (ROOT / "course-definition.yml").read_text(encoding="utf-8")
    stages = []
    in_stages = False
    current = {}
    for line in text.splitlines():
        if line.startswith("stages:"):
            in_stages = True
            continue
        if in_stages:
            if line and not line.startswith((" ", "-", "#")):
                break
            m_slug = re.match(r"^\s*-\s*slug:\s*[\"']?([^\"'\s]+)", line)
            if m_slug:
                if current:
                    stages.append(current)
                current = {"slug": m_slug.group(1)}
            m_name = re.match(r"^\s*name:\s*[\"']?(.+?)[\"']?\s*$", line)
            if m_name and current:
                current["name"] = m_name.group(1)
    if current:
        stages.append(current)
    return stages


def main():
    stages = parse_stages()

    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help", "list"):
        print("Available stages:")
        for i, s in enumerate(stages, 1):
            print(f"  {i:2d}. [{s['slug']}] {s.get('name', '')}")
        print("\nUsage:")
        print("  uv run python test.py <stage_num>          # Test a single stage")
        print("  uv run python test.py <start> <end>        # Test a range of stages")
        return

    ensure_tester_built()

    start = int(sys.argv[1])
    end = int(sys.argv[2]) if len(sys.argv) > 2 else start
    selected = stages[start - 1 : end]

    test_cases = [
        {
            "slug": s["slug"],
            "tester_log_prefix": f"stage-{idx}",
            "title": f"Stage #{idx}: {s.get('name', s['slug'])}",
        }
        for idx, s in enumerate(selected, start=start)
    ]

    env = os.environ.copy()
    env["CODECRAFTERS_REPOSITORY_DIR"] = str(ROOT)
    env["CODECRAFTERS_TEST_CASES_JSON"] = json.dumps(test_cases)

    result = subprocess.run([str(TESTER_BIN)], env=env)
    sys.exit(result.returncode)


if __name__ == "__main__":
    main()