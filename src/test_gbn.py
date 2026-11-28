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


class TransferTests(unittest.TestCase):
    def test_transfer_matches_source(self):
        config = GBNConfig(
            udp_port=49201,
            data_size=1024,
            error_rate=10,
            lost_rate=10,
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

            receiver = GBNReceiver(config, TransferLogger(receiver_log), 49201)
            receiver_result = {}
            thread = threading.Thread(
                target=lambda: receiver_result.update(
                    receiver.receive_file(received, timeout_seconds=10)
                )
            )
            thread.start()

            sender = GBNSender(
                "127.0.0.1",
                49201,
                config,
                TransferLogger(sender_log),
            )
            sender_result = sender.send_file(source)
            thread.join(timeout=10)

            with open(received, "rb") as handle:
                self.assertEqual(handle.read(), payload)
            self.assertEqual(sender_result["timeouts"] >= 0, True)
            receiver.close()
            sender.socket.close()


if __name__ == "__main__":
    unittest.main()
