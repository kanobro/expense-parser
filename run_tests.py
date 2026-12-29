"""Сравнивает отчёт программы с ожидаемым для каждого теста."""

from pathlib import Path

from parser import build_report, parse_lines, read_lines

TESTS_DIR = Path(__file__).parent / "tests"


def run_test(input_path: Path) -> bool:
    """Запускает один тест: input_01.txt сравнивается с output_01.txt."""
    expected_path = TESTS_DIR / "outputs" / input_path.name.replace("input", "output")
    expected = expected_path.read_text(encoding="utf-8")
    actual = build_report(parse_lines(read_lines(input_path)))
    return actual == expected


def main() -> None:
    input_files = sorted((TESTS_DIR / "inputs").glob("input_*.txt"))
    passed = 0
    for input_path in input_files:
        ok = run_test(input_path)
        passed += ok
        print(f"{input_path.name}: {'PASS' if ok else 'FAIL'}")
    print(f"\nPassed {passed} of {len(input_files)} tests")


if __name__ == "__main__":
    main()
