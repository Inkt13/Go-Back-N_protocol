import binascii
import random
import socket
import struct
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from config import GBNConfig


DATA = 1
ACK = 2
END = 3
HEADER = struct.Struct(">BII")
CRC = struct.Struct(">H")


@dataclass
class PDU:
    kind: int
    seq: int
    payload: bytes = b""

    def encode(self) -> bytes:
        body = HEADER.pack(self.kind, self.seq, len(self.payload)) + self.payload
        return body + CRC.pack(binascii.crc_hqx(body, 0xFFFF))

    @classmethod
    def decode(cls, frame: bytes) -> "PDU":
        if len(frame) < HEADER.size + CRC.size:
            raise ValueError("frame is too short")
        header = frame[:-2]
        received_crc = CRC.unpack(frame[-2:])[0]
        calculated_crc = binascii.crc_hqx(header, 0xFFFF)
        if received_crc != calculated_crc:
            raise ValueError("CRC mismatch")
        kind, seq, length = HEADER.unpack(header[:HEADER.size])
        payload = header[HEADER.size:]
        if length != len(payload):
            raise ValueError("invalid payload length")
        return cls(kind, seq, payload)


class TransferLogger:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.Lock()
        self.count = 0

    def log_sender(self, seq: int, status: str, acked_no: int) -> None:
        with self.lock:
            self.count += 1
            with self.path.open("a", encoding="utf-8") as handle:
                handle.write(
                    f"{self.count}, pdu_to_send={seq}, status={status}, ackedNo={acked_no}\n"
                )

    def log_receiver(self, expected: int, received: int, status: str) -> None:
        with self.lock:
            self.count += 1
            with self.path.open("a", encoding="utf-8") as handle:
                handle.write(
                    f"{self.count}, pdu_exp={expected}, pdu_recv={received}, status={status}\n"
                )


class GBNSender:
    def __init__(
        self,
        remote_host: str,
        remote_port: int,
        config: GBNConfig,
        logger: TransferLogger,
        socket_object: Optional[socket.socket] = None,
    ):
        self.remote = (remote_host, remote_port)
        self.config = config
        self.logger = logger
        self.socket = socket_object or socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.socket.settimeout(0.05)
        self.random = random.Random(config.random_seed)
        self.stats = {
            "pdu_total": 0,
            "communications": 0,
            "timeouts": 0,
            "retransmissions": 0,
            "acknowledged": 0,
        }
        self.start_time = 0.0
        self.end_time = 0.0

    def _inject_loss_or_error(self, frame: bytes) -> Optional[bytes]:
        lost = self.random.randint(1, 100) <= self.config.lost_rate
        if lost:
            return None
        if self.random.randint(1, 100) <= self.config.error_rate:
            corrupted = bytearray(frame)
            if len(corrupted) > HEADER.size:
                index = self.random.randrange(HEADER.size, len(corrupted))
            else:
                index = 0
            corrupted[index] ^= 1
            return bytes(corrupted)
        return frame

    def _send_frame(self, pdu: PDU, status: str) -> None:
        frame = pdu.encode()
        transmitted = self._inject_loss_or_error(frame)
        if transmitted is not None:
            self.socket.sendto(transmitted, self.remote)
        self.stats["communications"] += 1
        acked = (self.base - 1) % self.config.seq_mod
        self.logger.log_sender(pdu.seq, status, acked)

    def send_file(self, file_path: str | Path) -> dict:
        file_path = Path(file_path)
        self.stats["pdu_total"] = 0
        self.base = self.config.init_seq_no
        self.next_seq = self.config.init_seq_no
        buffer = {}
        timer_deadline: Optional[float] = None
        end_queued = False
        self.start_time = time.monotonic()

        with file_path.open("rb") as source:
            while True:
                while (
                    not end_queued
                    and ((self.next_seq - self.base) % self.config.seq_mod)
                    < self.config.window_size
                ):
                    payload = source.read(self.config.data_size)
                    if payload:
                        pdu = PDU(DATA, self.next_seq, payload)
                    else:
                        pdu = PDU(END, self.next_seq)
                        end_queued = True
                    buffer[self.next_seq] = pdu
                    self._send_frame(pdu, "New")
                    self.stats["pdu_total"] += 1
                    self.next_seq = (self.next_seq + 1) % self.config.seq_mod
                    if timer_deadline is None:
                        timer_deadline = time.monotonic() + self.config.timeout_ms / 1000

                try:
                    frame, _ = self.socket.recvfrom(65535)
                    ack = PDU.decode(frame)
                    if ack.kind != ACK:
                        continue
                    acked_seq = ack.seq
                    outstanding = (self.next_seq - self.base) % self.config.seq_mod
                    ack_distance = (acked_seq - self.base) % self.config.seq_mod
                    if ack_distance < outstanding:
                        old_base = self.base
                        self.base = (acked_seq + 1) % self.config.seq_mod
                        self.stats["acknowledged"] += ack_distance + 1
                        for distance in range(ack_distance + 1):
                            buffer.pop((old_base + distance) % self.config.seq_mod, None)
                        timer_deadline = (
                            time.monotonic() + self.config.timeout_ms / 1000
                            if self.base != self.next_seq
                            else None
                        )
                except socket.timeout:
                    pass
                except (ValueError, struct.error):
                    continue

                if end_queued and self.base == self.next_seq:
                    break

                if timer_deadline is not None and time.monotonic() >= timer_deadline:
                    self.stats["timeouts"] += 1
                    seq_no = self.base
                    while (
                        ((seq_no - self.base) % self.config.seq_mod)
                        < ((self.next_seq - self.base) % self.config.seq_mod)
                    ):
                        pdu = buffer.get(seq_no)
                        if pdu is not None:
                            self.stats["retransmissions"] += 1
                            self._send_frame(pdu, "TO")
                        seq_no = (seq_no + 1) % self.config.seq_mod
                    timer_deadline = time.monotonic() + self.config.timeout_ms / 1000

        self.end_time = time.monotonic()
        return {**self.stats, "elapsed_ms": round((self.end_time - self.start_time) * 1000, 2)}


class GBNReceiver:
    def __init__(self, config: GBNConfig, logger: TransferLogger, listen_port: Optional[int] = None):
        self.config = config
        self.logger = logger
        self.port = listen_port or config.udp_port
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.socket.bind(("0.0.0.0", self.port))
        self.socket.settimeout(0.1)
        self.random = random.Random(config.random_seed)
        self.stats = {
            "received_ok": 0,
            "data_errors": 0,
            "sequence_errors": 0,
            "lost_acknowledgments": 0,
            "corrupt_acknowledgments": 0,
        }
        self._running = False

    def _send_ack(self, seq: int, address) -> None:
        ack = PDU(ACK, seq).encode()
        if self.random.randint(1, 100) <= self.config.lost_rate:
            self.stats["lost_acknowledgments"] += 1
            return
        if self.random.randint(1, 100) <= self.config.error_rate:
            corrupt = bytearray(ack)
            corrupt[-1] ^= 1
            ack = bytes(corrupt)
            self.stats["corrupt_acknowledgments"] += 1
        self.socket.sendto(ack, address)

    def receive_file(self, output_path: str | Path, timeout_seconds: float = 300) -> dict:
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        expected = self.config.init_seq_no
        last_ack = (expected - 1) % self.config.seq_mod
        start = time.monotonic()
        bytes_received = 0
        end_linger_deadline: Optional[float] = None
        self._running = True

        with output_path.open("wb") as output:
            while self._running:
                if time.monotonic() - start > timeout_seconds:
                    raise TimeoutError("receiver timed out waiting for the file")
                if (
                    end_linger_deadline is not None
                    and time.monotonic() >= end_linger_deadline
                ):
                    break
                try:
                    frame, address = self.socket.recvfrom(65535)
                except socket.timeout:
                    continue

                try:
                    pdu = PDU.decode(frame)
                except (ValueError, struct.error):
                    self.stats["data_errors"] += 1
                    self.logger.log_receiver(expected, -1, "DataErr")
                    self._send_ack(last_ack, address)
                    continue

                if pdu.kind not in (DATA, END):
                    continue

                if end_linger_deadline is not None:
                    if pdu.kind == END and pdu.seq == last_ack:
                        self._send_ack(last_ack, address)
                    continue

                if pdu.seq != expected:
                    self.stats["sequence_errors"] += 1
                    self.logger.log_receiver(expected, pdu.seq, "NoErr")
                    self._send_ack(last_ack, address)
                    continue

                self.logger.log_receiver(expected, pdu.seq, "OK")
                self.stats["received_ok"] += 1
                last_ack = pdu.seq
                self._send_ack(last_ack, address)

                if pdu.kind == END:
                    end_linger_deadline = (
                        time.monotonic()
                        + self.config.timeout_ms / 1000
                        + self.socket.gettimeout()
                    )
                    continue

                output.write(pdu.payload)
                bytes_received += len(pdu.payload)
                expected = (expected + 1) % self.config.seq_mod

        return {
            **self.stats,
            "bytes_received": bytes_received,
            "elapsed_ms": round((time.monotonic() - start) * 1000, 2),
        }

    def close(self) -> None:
        self._running = False
        self.socket.close()
