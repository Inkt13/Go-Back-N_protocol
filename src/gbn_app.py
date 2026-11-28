import argparse
import json
import sys
import threading
from pathlib import Path

from config import load_config
from gbn_protocol import GBNSender, GBNReceiver, TransferLogger


def default_config_path() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / "config.ini"
    return Path(__file__).resolve().parent / "config.ini"


def send(args) -> None:
    config = load_config(args.config)
    log_dir = Path(args.log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)
    logger = TransferLogger(log_dir / f"{Path(args.file).name}.sender.log")
    sender = GBNSender(args.remote_host, args.remote_port, config, logger)
    stats = sender.send_file(args.file)
    print(json.dumps(stats, indent=2))
    with (log_dir / f"{Path(args.file).name}.sender.json").open("w", encoding="utf-8") as handle:
        json.dump(stats, handle, indent=2)
    sender.socket.close()


def receive(args) -> None:
    config = load_config(args.config)
    log_dir = Path(args.log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)
    logger = TransferLogger(log_dir / f"{Path(args.output).name}.receiver.log")
    receiver = GBNReceiver(config, logger, args.listen_port)
    print(f"Listening on UDP port {receiver.port}")
    stats = receiver.receive_file(args.output, args.timeout)
    print(json.dumps(stats, indent=2))
    with (log_dir / f"{Path(args.output).name}.receiver.json").open("w", encoding="utf-8") as handle:
        json.dump(stats, handle, indent=2)
    receiver.close()


def both(args) -> None:
    config = load_config(args.config)
    log_dir = Path(args.log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)
    receive_result = {}
    send_result = {}

    receiver_logger = TransferLogger(log_dir / f"{Path(args.output).name}.receiver.log")
    sender_logger = TransferLogger(log_dir / f"{Path(args.file).name}.sender.log")
    receiver = GBNReceiver(config, receiver_logger, args.listen_port)
    sender = GBNSender(args.remote_host, args.remote_port, config, sender_logger)

    def receive_thread() -> None:
        receive_result.update(receiver.receive_file(args.output, args.timeout))

    def send_thread() -> None:
        send_result.update(sender.send_file(args.file))

    thread_receiver = threading.Thread(target=receive_thread)
    thread_sender = threading.Thread(target=send_thread)
    thread_receiver.start()
    thread_sender.start()
    thread_receiver.join()
    thread_sender.join()
    print(json.dumps({"sender": send_result, "receiver": receive_result}, indent=2))
    receiver.close()
    sender.socket.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Reliable UDP file transfer using Go-Back-N")
    sub = parser.add_subparsers(dest="command", required=True)

    send_parser = sub.add_parser("send")
    send_parser.add_argument("--config", default=str(default_config_path()))
    send_parser.add_argument("--file", required=True)
    send_parser.add_argument("--remote-host", default="127.0.0.1")
    send_parser.add_argument("--remote-port", type=int, required=True)
    send_parser.add_argument("--log-dir", default="logs")
    send_parser.set_defaults(func=send)

    receive_parser = sub.add_parser("receive")
    receive_parser.add_argument("--config", default=str(default_config_path()))
    receive_parser.add_argument("--output", required=True)
    receive_parser.add_argument("--listen-port", type=int)
    receive_parser.add_argument("--timeout", type=float, default=300)
    receive_parser.add_argument("--log-dir", default="logs")
    receive_parser.set_defaults(func=receive)

    both_parser = sub.add_parser("both")
    both_parser.add_argument("--config", default=str(default_config_path()))
    both_parser.add_argument("--file", required=True)
    both_parser.add_argument("--output", required=True)
    both_parser.add_argument("--remote-host", default="127.0.0.1")
    both_parser.add_argument("--remote-port", type=int, required=True)
    both_parser.add_argument("--listen-port", type=int)
    both_parser.add_argument("--timeout", type=float, default=300)
    both_parser.add_argument("--log-dir", default="logs")
    both_parser.set_defaults(func=both)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
