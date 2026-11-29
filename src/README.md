# Go-Back-N Reliable File Transfer

This project implements reliable UDP file transfer using a Go-Back-N sliding window.
The protocol design document is `docs/gbn-design.md` in the source checkout.

## Requirements

- Python 3.10 or later to run the Python scripts or build the executables
- No third-party packages are needed for Python file transfer
- No Python installation is needed to run the Windows executables

## Choose how to run

You can run the Python scripts from the source checkout or use the portable
Windows executables created by the packaging script. The transfer commands and
options are the same in both methods.

### Windows executable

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

The executables are portable command-line programs, not a setup wizard. In the
examples below, run commands from the extracted `GoBackN_Windows` folder, where
`GoBackN.exe`, `GBNLogAnalyzer.exe`, and `config.ini` are together.

### Python scripts

Run the Python commands below from the `src` folder. Python 3.10 or later is
required. No third-party packages are needed for file transfer. The scripts use
`config.ini` in `src` by default. Pass `--config` to use a different file.

## Configuration

Edit `config.ini` beside `GoBackN.exe` when using the executable, or
`src/config.ini` when running the Python script:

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

Start the receiver on the destination computer. Use the command for the method
you chose:

```powershell
.\GoBackN.exe receive --output received.bin --listen-port 48888
```

```powershell
python .\gbn_app.py receive --output received.bin --listen-port 48888
```

Start the sender on the other computer in another terminal:

```powershell
.\GoBackN.exe send --file test.bin --remote-host 127.0.0.1 --remote-port 48888
```

```powershell
python .\gbn_app.py send --file test.bin --remote-host 127.0.0.1 --remote-port 48888
```

## Run full-duplex transfer

Run one command on each host. These examples use the executable; replace
`.\GoBackN.exe` with `python .\gbn_app.py` to run from the `src` folder.

Host A:

```powershell
.\GoBackN.exe both --listen-port 48888 --remote-port 48889 --file a.bin --output from_b.bin
```

Host B:

```powershell
.\GoBackN.exe both --listen-port 48889 --remote-port 48888 --file b.bin --output from_a.bin
```

## Analyze logs

The analyzer also has both executable and Python forms:

```powershell
.\GBNLogAnalyzer.exe logs --csv performance.csv
```

```powershell
python .\analyze_logs.py logs --csv performance.csv
```

The analyzer produces a transfer-level CSV data sheet and a PNG dashboard with:
- PDU count and successful receipt
- communication and retransmission counts
- data, sequence, lost-ACK, and corrupt-ACK errors
- delivery success and transfer throughput

Use `--figures analysis.png` to choose a different figure path.

## Test reports (Python source only)

The Windows executable package does not include the test-report script. From
the `src` folder in the source checkout, run the unit and integrated test
suites and create screenshot-ready text reports:

```powershell
python .\run_test_reports.py
```

The reports are written to `src/test_results/`:
- `unit_test_results.txt`
- `integrated_test_results.txt`
- `test_results.txt`
