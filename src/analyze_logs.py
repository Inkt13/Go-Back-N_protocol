import argparse
import csv
import re
from pathlib import Path


SENDER_RE = re.compile(r"status=(New|TO|RT)")
RECEIVER_RE = re.compile(r"status=(OK|DataErr|NoErr)")


def summarize(path: str | Path) -> dict:
    path = Path(path)
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    sender_status = SENDER_RE.findall(text)
    receiver_status = RECEIVER_RE.findall(text)
    return {
        "file": path.name,
        "send_receive_records": len(text.splitlines()),
        "new_packets": sender_status.count("New"),
        "timeout_retransmissions": sender_status.count("TO"),
        "retransmissions": sender_status.count("RT"),
        "correct_receives": receiver_status.count("OK"),
        "data_errors": receiver_status.count("DataErr"),
        "sequence_errors": receiver_status.count("NoErr"),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze GBN transfer logs")
    parser.add_argument("log_dir", help="Directory containing transfer log files")
    parser.add_argument("--csv", default="", help="Optional CSV output path")
    args = parser.parse_args()

    log_dir = Path(args.log_dir)
    rows = [summarize(path) for path in sorted(log_dir.glob("*.*.log"))]
    for row in rows:
        print(", ".join(f"{key}={value}" for key, value in row.items()))

    if args.csv:
        with open(args.csv, "w", newline="", encoding="utf-8") as handle:
            if rows:
                writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
        print(f"CSV written to {args.csv}")


if __name__ == "__main__":
    main()
