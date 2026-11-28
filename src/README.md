# Go-Back-N Reliable File Transfer

This project implements reliable UDP file transfer using a Go-Back-N sliding window.
See the [protocol design](../docs/gbn-design.md) for frame format, state diagrams,
ACK/retransmission rules, configuration, and error handling.

## Requirements

- Python 3.10 or later
- No third-party Python packages

## Windows executable

From the project root, install the build tool and run the packaging script:

```powershell
python -m pip install -r requirements-build.txt
.\package_windows.ps1
```

The script creates `dist\GoBackN_Windows.zip` with portable
`GoBackN.exe` and `GBNLogAnalyzer.exe` executables, the editable `config.ini`,
and this README. It also creates `dist\GoBackN_Source.zip` with the source code
and project PDFs. Extract the Windows ZIP and run an executable from PowerShell
or Command Prompt. No Python installation is needed on the target Windows PC.

The executables are portable command-line programs, not a setup wizard. Keep
`config.ini` beside `GoBackN.exe`, or pass another file with `--config`.

## Configuration

Edit `src/config.ini`:

- `UDPPort`: default receiver UDP port
- `DataSize`: maximum payload size in bytes (4 KB or less)
- `ErrorRate`: percentage of packets randomly corrupted
- `LostRate`: percentage of packets randomly lost
- `SWSize`: sender window size
- `InitSeqNo`: initial sequence number
- `SeqBits`: sequence-number size
- `Timeout`: timeout in milliseconds
- `RandomSeed`: reproducible simulation seed

## Run one-way transfer

Start receiver:

```powershell
cd src
python gbn_app.py receive --config config.ini --output received.bin --listen-port 48888
```

Start sender in another terminal:

```powershell
cd src
python gbn_app.py send --config config.ini --file test.bin --remote-host 127.0.0.1 --remote-port 48888
```

## Run full-duplex transfer

Host A:

```powershell
python gbn_app.py both --config config.ini --listen-port 48888 --remote-port 48889 --file a.bin --output from_b.bin
```

Host B:

```powershell
python gbn_app.py both --config config.ini --listen-port 48889 --remote-port 48888 --file b.bin --output from_a.bin
```

## Analyze logs

```powershell
python analyze_logs.py logs --csv performance.csv
```

The analyzer produces a transfer-level CSV data sheet and a PNG dashboard with:
- PDU count and successful receipt
- communication and retransmission counts
- data, sequence, lost-ACK, and corrupt-ACK errors
- delivery success and transfer throughput

Use `--figures analysis.png` to choose a different figure path.

## Test reports

Run unit and integrated test suites and create screenshot-ready text reports:

```powershell
cd src
python run_test_reports.py
```

The reports are written to `src/test_results/`:
- `unit_test_results.txt`
- `integrated_test_results.txt`
- `test_results.txt`
