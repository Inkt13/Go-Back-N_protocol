# Go-Back-N Reliable File Transfer: Design

## Requirements and system model

The application transfers a binary file over UDP. UDP may lose, corrupt, duplicate,
or reorder datagrams; the application supplies ordered, duplicate-free delivery and
detects corruption. The sender and receiver share the same protocol configuration.
The implementation supports one-way `send`/`receive` processes and full-duplex
`both` mode, where each endpoint runs sender and receiver threads.

The sender reads the file incrementally, keeps at most `SWSize` unacknowledged
PDUs in its retransmission buffer, and appends one END PDU after reaching EOF. The receiver writes
only the next expected DATA PDU. It discards out-of-order data and repeats its
last cumulative ACK. A final-ACK linger period allows it to acknowledge a
retransmitted END if the original END acknowledgment was lost.

## Frame format

All integers use network byte order. The encoded frame is:

| Field | Size | Description |
|---|---:|---|
| Kind | 1 byte | DATA=1, ACK=2, END=3 |
| Sequence | 4 bytes | PDU sequence number |
| Payload length | 4 bytes | Number of payload bytes |
| Payload | 0-4096 bytes | File bytes for DATA; empty for ACK/END |
| CRC | 2 bytes | CRC-16/CCITT over header and payload |

`PDU.encode` and `PDU.decode` implement serialization and CRC/length checking.
Malformed or corrupt frames are discarded; the receiver responds with its last
cumulative ACK. CRC is for accidental corruption detection, not authentication.

## Sliding-window rules and state

For `m = SeqBits`, sequence numbers range from `0` through `2^m - 1` and all
sequence arithmetic is modulo `2^m`. The configured window must be at least one
and strictly smaller than the sequence space, which avoids ambiguity between
old and current cumulative ACKs. `base` is the oldest unacknowledged sequence;
`next_seq` is the next sequence to send. An ACK for sequence `n` cumulatively
acknowledges through `n`, but is accepted only when it falls within the current
outstanding window. One timer is maintained for the oldest unacknowledged PDU.
On expiry, every outstanding PDU is retransmitted in sequence order.

The sender's `buffer` dictionary is the bounded retransmission queue, keyed by
sequence number. It also reads only enough source data to fill available window
slots, so memory use is bounded by the window. Sequence numbers can wrap
repeatedly during a transfer. The receiver uses only `expected` and `last_ack`,
so it does not buffer out-of-order payloads.

### Sender flow

```mermaid
flowchart TD
    A[Read next file chunk] --> B[Fill window while capacity remains]
    B --> C[Start timer if this is the first outstanding PDU]
    C --> D{Receive valid cumulative ACK?}
    D -- Yes --> E[Advance base and discard acknowledged buffer entries]
    E --> F{All PDUs sent and acknowledged?}
    F -- Yes --> G[Finish]
    F -- No --> B
    D -- No / corrupt / irrelevant --> H{Timer expired?}
    H -- No --> D
    H -- Yes --> I[Retransmit every outstanding PDU]
    I --> D
```

### Receiver state

```mermaid
stateDiagram-v2
    [*] --> Receiving
    Receiving --> Receiving: valid expected DATA / write, ACK(seq), advance expected
    Receiving --> Receiving: corrupt or out-of-order DATA / discard, repeat last ACK
    Receiving --> EndLinger: expected END / ACK(END), start linger timer
    EndLinger --> EndLinger: duplicate END / repeat final ACK
    EndLinger --> [*]: linger expires
```

### Normal transfer time sequence

```text
Sender                                      Receiver
  |--- DATA(n) ------------------------------>|
  |--- DATA(n+1) (window allows) ------------>|
  |<------------------------------- ACK(n) ---|
  |--- DATA(n+2) ---------------------------->|
  |<----------------------------- ACK(n+1) ---|
  |--- END(k) -------------------------------->|
  |<-------------------------------- ACK(k) ---|
  |                                           | linger for duplicate END
```

If a DATA/ACK is lost or corrupt, the timer expires and the sender retransmits
the entire outstanding window. If the final ACK is lost, the receiver remains in
EndLinger for one retransmission interval plus its receive polling interval and
re-ACKs a duplicate END.

## Configuration and initialization

`load_config` reads `[GBN]` settings from `config.ini` before constructing
`GBNConfig`. Startup validation rejects invalid ports, payload sizes, error
percentages, sequence widths/numbers, window sizes, and non-positive timeouts.

| Setting | Meaning | Default |
|---|---|---:|
| `UDPPort` | Receiver port | 48888 |
| `DataSize` | DATA payload bytes, 1-4096 | 1024 |
| `ErrorRate` | Independent simulated corruption percentage | 10 |
| `LostRate` | Simulated loss percentage | 10 |
| `SWSize` | Sender window | 4 |
| `InitSeqNo` | Initial sequence number | 1 |
| `SeqBits` | Sequence number width, 1-32 | 16 |
| `Timeout` | Retransmission timeout in milliseconds | 500 |
| `RandomSeed` | Reproducible simulation seed | 12345 |

CLI arguments can override the config's UDP port for a specific send or receive
endpoint. In `both` mode, sender and receiver run in separate threads and
communicate over UDP; one-way mode is intended to run as separate OS processes.
Protocol state is owned by each sender/receiver instance, so no additional
inter-thread packet queue is needed. The window buffer is the protocol's queue.

## Components, errors, and observability

- `GBNConfig` / `load_config`: parse and validate runtime parameters.
- `PDU`: build and validate DATA, ACK, and END frames.
- `GBNSender`: window management, cumulative ACK processing, timer, retransmit.
- `GBNReceiver`: expected-sequence check, ordered file writes, ACK and END linger.
- `TransferLogger`: append-only sender/receiver event logs, protected by a lock.
- `gbn_app.py`: CLI entry points and thread orchestration for full-duplex mode.
- `analyze_logs.py`: summarizes transfer logs and optional CSV/PNG output.

| Condition | Receiver action | Sender recovery |
|---|---|---|
| Corrupt/short frame | Count data error; repeat last ACK | Timeout and retransmit window |
| Missing DATA | Discard later out-of-order frames; ACK last in-order PDU | Timeout and retransmit window |
| Lost/corrupt ACK | No special receiver action | Timeout and retransmit window |
| Duplicate DATA | Treat as out of order; repeat last ACK | Cumulative ACK clears window |
| Lost final ACK | Re-ACK duplicate END during linger | Retransmit END until acknowledged |
| Invalid config | Raise `ValueError` during initialization | Do not start transfer |

Sender logs record sequence, send status, and cumulative ACK; receiver logs
record expected/received sequence and status. JSON summaries include packet,
timeout, retransmission, error, byte, and elapsed-time statistics. The log
analyzer combines sender/receiver data for delivery and throughput reports.

## Scope notes

The protocol is a teaching/demo transport: it has no authentication, encryption,
resume across process restarts, or transfer identifier for concurrent senders
sharing one UDP endpoint. Reliability assumes sender and receiver remain alive
for the duration of a transfer.
