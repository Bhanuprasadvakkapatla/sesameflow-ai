"""Enforce per-module statement coverage without hiding misses behind the average."""
from pathlib import Path

from coverage import Coverage


def main():
    coverage = Coverage()
    coverage.load()
    for module in sorted(Path("app").glob("*.py")):
        _, statements, _, missed, _ = coverage.analysis2(str(module))
        if not statements:
            continue
        percent = 100 * (len(statements) - len(missed)) / len(statements)
        if percent < 80:
            raise SystemExit(f"{module} covers {percent:.2f}% of statements, below 80%")
    print("All application modules met the 80% statement coverage floor.")


if __name__ == "__main__":
    main()
