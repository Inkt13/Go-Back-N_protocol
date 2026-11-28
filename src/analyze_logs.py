import argparse
import csv
import json
import re
from pathlib import Path
from typing import Iterable


SENDER_RE = re.compile(r"status=(New|TO|RT)")
RECEIVER_RE = re.compile(r"status=(OK|DataErr|NoErr)")


def summarize(path: str | Path) -> dict:
    path = Path(path)
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    sender_status = SENDER_RE.findall(text)
    receiver_status = RECEIVER_RE.findall(text)
    row = {
        "file": path.name,
        "send_receive_records": len(text.splitlines()),
        "new_packets": sender_status.count("New"),
        "timeout_retransmissions": sender_status.count("TO"),
        "retransmissions": sender_status.count("RT"),
        "correct_receives": receiver_status.count("OK"),
        "data_errors": receiver_status.count("DataErr"),
        "sequence_errors": receiver_status.count("NoErr"),
    }

    json_path = path.with_suffix(".json")
    if json_path.exists():
        try:
            json_stats = json.loads(json_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            json_stats = {}
        row.update(json_stats)

    pdu_total = int(row.get("pdu_total", 0) or 0)
    communications = int(row.get("communications", 0) or 0)
    retransmissions = (
        int(row.get("retransmissions", 0) or 0)
        + int(row.get("timeout_retransmissions", 0) or 0)
    )
    acknowledged = int(row.get("acknowledged", 0) or 0)
    received_ok = int(row.get("received_ok", 0) or 0)
    data_errors = int(row.get("data_errors", 0) or 0)
    sequence_errors = int(row.get("sequence_errors", 0) or 0)
    elapsed_ms = float(row.get("elapsed_ms", 0) or 0)
    bytes_received = int(row.get("bytes_received", 0) or 0)

    row["total_retransmissions"] = retransmissions
    row["retransmission_rate_pct"] = (
        round(retransmissions * 100 / pdu_total, 2) if pdu_total else 0.0
    )
    row["link_efficiency_pct"] = (
        round(pdu_total * 100 / communications, 2) if communications else 0.0
    )
    row["delivery_success_pct"] = (
        round(received_ok * 100 / pdu_total, 2) if pdu_total else 0.0
    )
    row["acknowledgement_success_pct"] = (
        round(acknowledged * 100 / pdu_total, 2) if pdu_total else 0.0
    )
    row["receiver_error_pct"] = (
        round((data_errors + sequence_errors) * 100 / received_ok, 2)
        if received_ok
        else 0.0
    )
    row["throughput_kbps"] = (
        round(bytes_received * 8 / elapsed_ms, 2) if elapsed_ms else 0.0
    )
    row["elapsed_seconds"] = round(elapsed_ms / 1000, 3)
    row["analysis_result"] = (
        "PASS"
        if pdu_total > 0
        and received_ok >= pdu_total - 1
        and bytes_received > 0
        and data_errors == 0
        and sequence_errors == 0
        else "CHECK"
    )
    return row


def merge_sender_receiver_rows(rows: Iterable[dict]) -> list[dict]:
    """Pair sender and receiver JSON/line results into a transfer-level sheet."""
    sender_rows = []
    receiver_rows = []
    for row in rows:
        if ".sender." in row["file"]:
            base = row["file"].split(".sender.", 1)[0]
            sender_rows.append((base, row))
        elif ".receiver." in row["file"]:
            base = row["file"].split(".receiver.", 1)[0]
            receiver_rows.append((base, row))
        else:
            receiver_rows.append((Path(row["file"]).stem, row))

    paired_count = max(len(sender_rows), len(receiver_rows))
    merged = []
    for index in range(paired_count):
        sender_base, sender = (sender_rows[index] if index < len(sender_rows) else (None, {}))
        receiver_base, receiver = (
            receiver_rows[index] if index < len(receiver_rows) else (None, {})
        )
        transfer_name = (
            f"{sender_base} -> {receiver_base}"
            if sender_base and receiver_base
            else sender_base or receiver_base or "transfer"
        )
        transfer = {"transfer": transfer_name}
        transfer.update(
            {f"sender_{key}": value for key, value in sender.items() if key != "file"}
        )
        transfer.update(
            {f"receiver_{key}": value for key, value in receiver.items() if key != "file"}
        )
        pdu_total = int(transfer.get("sender_pdu_total", 0) or 0)
        received_ok = int(transfer.get("receiver_received_ok", 0) or 0)
        bytes_received = int(transfer.get("receiver_bytes_received", 0) or 0)
        elapsed = max(
            float(transfer.get("sender_elapsed_ms", 0) or 0),
            float(transfer.get("receiver_elapsed_ms", 0) or 0),
        )
        transfer["pdu_total"] = pdu_total
        transfer["received_ok"] = received_ok
        transfer["bytes_received"] = bytes_received
        transfer["elapsed_ms"] = elapsed
        transfer["delivery_success_pct"] = (
            round(received_ok * 100 / pdu_total, 2) if pdu_total else 0.0
        )
        transfer["throughput_kbps"] = (
            round(bytes_received * 8 / elapsed, 2) if elapsed else 0.0
        )
        transfer["result"] = (
            "PASS"
            if pdu_total > 0
            and received_ok == pdu_total
            and int(transfer.get("receiver_data_errors", 0) or 0) == 0
            and int(transfer.get("receiver_sequence_errors", 0) or 0) == 0
            else "CHECK"
        )
        merged.append(transfer)
    return merged


def write_csv(path: str | Path, rows: list[dict]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fieldnames = list(rows[0])
    for row in rows:
        for key in row:
            if key not in fieldnames:
                fieldnames.append(key)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def create_figures(rows: list[dict], output_path: str | Path) -> bool:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("Matplotlib is unavailable; CSV analysis was created without figures.")
        return False

    if not rows:
        return False

    labels = [str(row.get("transfer", row.get("file", "Transfer"))) for row in rows]
    fig, axes = plt.subplots(2, 2, figsize=(12, 8))

    axes[0, 0].bar(labels, [row.get("pdu_total", 0) for row in rows], label="PDUs")
    axes[0, 0].bar(
        labels,
        [row.get("received_ok", 0) for row in rows],
        alpha=0.75,
        label="Received OK",
    )
    axes[0, 0].set_title("PDUs vs. Successfully Received")
    axes[0, 0].set_ylabel("Count")
    axes[0, 0].legend()

    sender_comm = [row.get("sender_communications", 0) or 0 for row in rows]
    retrans = [row.get("sender_retransmissions", 0) or 0 for row in rows]
    axes[0, 1].bar(labels, sender_comm, label="Communications")
    axes[0, 1].bar(labels, retrans, alpha=0.75, label="RT retransmissions")
    axes[0, 1].set_title("Communication and Retransmission Count")
    axes[0, 1].set_ylabel("Count")
    axes[0, 1].legend()

    data_errors = [row.get("receiver_data_errors", 0) or 0 for row in rows]
    seq_errors = [row.get("receiver_sequence_errors", 0) or 0 for row in rows]
    lost_ack = [row.get("receiver_lost_acknowledgments", 0) or 0 for row in rows]
    corrupt_ack = [row.get("receiver_corrupt_acknowledgments", 0) or 0 for row in rows]
    x = range(len(labels))
    width = 0.22
    axes[1, 0].bar([i - 1.5 * width for i in x], data_errors, width, label="Data errors")
    axes[1, 0].bar([i - 0.5 * width for i in x], seq_errors, width, label="Sequence errors")
    axes[1, 0].bar([i + 0.5 * width for i in x], lost_ack, width, label="Lost ACKs")
    axes[1, 0].bar([i + 1.5 * width for i in x], corrupt_ack, width, label="Corrupt ACKs")
    axes[1, 0].set_xticks(list(x), labels)
    axes[1, 0].set_title("Error and ACK Analysis")
    axes[1, 0].set_ylabel("Count")
    axes[1, 0].legend(fontsize=8)

    throughput = [row.get("throughput_kbps", 0) or 0 for row in rows]
    success = [row.get("delivery_success_pct", 0) or 0 for row in rows]
    axes[1, 1].bar(labels, throughput, color="tab:purple", label="Throughput (kbps)")
    axes[1, 1].set_ylabel("Throughput (kbps)", color="tab:purple")
    ax_success = axes[1, 1].twinx()
    ax_success.plot(labels, success, color="tab:green", marker="o", label="Delivery (%)")
    ax_success.set_ylabel("Delivery success (%)", color="tab:green")
    ax_success.set_ylim(0, 105)
    axes[1, 1].set_title("Performance and Delivery")

    fig.suptitle("Go-Back-N Transfer Analysis")
    fig.tight_layout()
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze GBN transfer logs")
    parser.add_argument("log_dir", help="Directory containing transfer log files")
    parser.add_argument("--csv", default="", help="Optional CSV output path")
    parser.add_argument(
        "--figures",
        default="",
        help="Optional PNG figure output path (default: analysis.png beside --csv)",
    )
    args = parser.parse_args()

    log_dir = Path(args.log_dir)
    rows = [summarize(path) for path in sorted(log_dir.glob("*.*.log"))]
    transfer_rows = merge_sender_receiver_rows(rows)

    if args.csv:
        write_csv(args.csv, transfer_rows)
        print(f"CSV written to {args.csv}")

    print("Transfer analysis:")
    for row in transfer_rows:
        print(
            " | ".join(
                (
                    f"transfer={row['transfer']}",
                    f"result={row['result']}",
                    f"PDUs={row['pdu_total']}",
                    f"received={row['received_ok']}",
                    f"delivery={row['delivery_success_pct']}%",
                    f"throughput={row['throughput_kbps']} kbps",
                    f"bytes={row['bytes_received']}",
                )
            )
        )

    figure_path = args.figures
    if not figure_path and args.csv:
        figure_path = str(Path(args.csv).with_name("analysis.png"))
    if figure_path:
        if create_figures(transfer_rows, figure_path):
            print(f"Figures written to {figure_path}")


if __name__ == "__main__":
    main()
