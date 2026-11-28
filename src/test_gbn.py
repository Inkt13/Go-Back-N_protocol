import os
import tempfile
import threading
import unittest

from config import GBNConfig
from gbn_protocol import PDU, DATA, ACK, END, GBNSender, GBNReceiver, TransferLogger


class PDUTests(unittest.TestCase):
    def test_crc_round_trip(self):
        pdu = PDU(DATA, 7, b"hello")
        decoded = PDU.decode(pdu.encode())
        self.assertEqual(decoded, pdu)

    def test_crc_detects_error(self):
        frame = bytearray(PDU(DATA, 7, b"hello").encode())
        frame[-1] ^= 1
        with self.assertRaises(ValueError):
            PDU.decode(bytes(frame))

    def test_ack_round_trip(self):
        pdu = PDU(ACK, 12)
        decoded = PDU.decode(pdu.encode())
        self.assertEqual(decoded, pdu)

    def test_end_pdu_round_trip(self):
        pdu = PDU(END, 20)
        decoded = PDU.decode(pdu.encode())
        self.assertEqual(decoded, pdu)

    def test_short_frame_is_rejected(self):
        with self.assertRaises(ValueError):
            PDU.decode(b"\x01\x02")


class TransferTests(unittest.TestCase):
    def _run_transfer(self, error_rate: int, lost_rate: int, port: int):
        config = GBNConfig(
            udp_port=port,
            data_size=1024,
            error_rate=error_rate,
            lost_rate=lost_rate,
            window_size=4,
            init_seq_no=1,
            seq_bits=16,
            timeout_ms=100,
            random_seed=99,
        )
        with tempfile.TemporaryDirectory() as temp:
            source = os.path.join(temp, "source.bin")
            received = os.path.join(temp, "received.bin")
            sender_log = os.path.join(temp, "sender.log")
            receiver_log = os.path.join(temp, "receiver.log")
            payload = bytes((index * 37) % 256 for index in range(10000))
            with open(source, "wb") as handle:
                handle.write(payload)

            receiver = GBNReceiver(config, TransferLogger(receiver_log), port)
            receiver_result = {}
            thread = threading.Thread(
                target=lambda: receiver_result.update(
                    receiver.receive_file(received, timeout_seconds=10)
                ),
                name="receiver-thread",
            )
            thread.start()

            sender = GBNSender(
                "127.0.0.1",
                port,
                config,
                TransferLogger(sender_log),
            )
            sender_result = sender.send_file(source)
            thread.join(timeout=10)

            with open(received, "rb") as handle:
                self.assertEqual(handle.read(), payload)
            self.assertFalse(thread.is_alive(), "Receiver thread did not finish")
            self.assertGreater(receiver_result["received_ok"], 0)
            receiver.close()
            sender.socket.close()
            return sender_result, receiver_result

    def test_transfer_matches_source_without_loss(self):
        sender_result, receiver_result = self._run_transfer(
            error_rate=0,
            lost_rate=0,
            port=49202,
        )
        self.assertEqual(sender_result["timeouts"], 0)
        self.assertEqual(receiver_result["data_errors"], 0)
        self.assertEqual(receiver_result["sequence_errors"], 0)

    def test_transfer_matches_source_with_loss_and_errors(self):
        sender_result, receiver_result = self._run_transfer(
            error_rate=10,
            lost_rate=10,
            port=49203,
        )
        self.assertGreaterEqual(sender_result["pdu_total"], 10)
        self.assertGreaterEqual(receiver_result["received_ok"], 10)


if __name__ == "__main__":
    unittest.main()
