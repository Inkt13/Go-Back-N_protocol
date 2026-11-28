import sys
import time
import unittest
from datetime import datetime
from pathlib import Path


SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from test_gbn import PDUTests, TransferTests


class TextResult(unittest.TestResult):
    def __init__(self):
        super().__init__()
        self.case_results = []
        self.current_name = ""
        self.current_start = 0.0

    def startTest(self, test):
        super().startTest(test)
        self.current_name = test.id().split(".", 1)[-1]
        self.current_start = time.perf_counter()

    def stopTest(self, test):
        duration_ms = (time.perf_counter() - self.current_start) * 1000
        status = "PASS"
        detail = ""
        for failed_test, traceback in self.failures:
            if failed_test is test:
                status = "FAIL"
                detail = traceback
                break
        for errored_test, traceback in self.errors:
            if errored_test is test:
                status = "ERROR"
                detail = traceback
                break
        for skipped_test, reason in self.skipped:
            if skipped_test is test:
                status = "SKIP"
                detail = reason
                break
        self.case_results.append(
            {
                "name": self.current_name,
                "status": status,
                "duration_ms": duration_ms,
                "detail": detail,
            }
        )
        super().stopTest(test)


def run_suite(test_cases, title: str) -> tuple[TextResult, str]:
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(test_cases)
    result = TextResult()
    suite.run(result)

    lines = [
        title,
        "=" * len(title),
        f"Run date/time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"Python: {sys.version.split()[0]}",
        "",
        "TEST CASE RESULTS",
        "-" * 72,
    ]
    for index, case in enumerate(result.case_results, start=1):
        lines.append(
            f"{index}. [{case['status']}] {case['name']} "
            f"- {case['duration_ms']:.1f} ms"
        )
        if case["detail"]:
            lines.append(case["detail"].rstrip())

    lines.extend(
        [
            "",
            "SUMMARY",
            "-" * 72,
            f"Total:  {result.testsRun}",
            f"Passed: {len([c for c in result.case_results if c['status'] == 'PASS'])}",
            f"Failed: {len(result.failures)}",
            f"Errors: {len(result.errors)}",
            f"Skipped: {len(result.skipped)}",
            f"Overall: {'PASS' if result.wasSuccessful() else 'FAIL'}",
        ]
    )
    return result, "\n".join(lines) + "\n"


def main() -> int:
    output_dir = SRC_DIR / "test_results"
    output_dir.mkdir(parents=True, exist_ok=True)

    unit_result, unit_text = run_suite(PDUTests, "UNIT TEST REPORT")
    integration_result, integration_text = run_suite(
        TransferTests,
        "INTEGRATED TEST REPORT",
    )

    (output_dir / "unit_test_results.txt").write_text(unit_text, encoding="utf-8")
    (output_dir / "integrated_test_results.txt").write_text(
        integration_text,
        encoding="utf-8",
    )
    combined = unit_text + "\n" + integration_text
    (output_dir / "test_results.txt").write_text(combined, encoding="utf-8")

    print(unit_text, end="")
    print("\n" + integration_text, end="")
    print(f"\nReports written to: {output_dir}")

    return 0 if unit_result.wasSuccessful() and integration_result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
