# Go-Back-N Reliable File Transfer

This project transfers files reliably over UDP using the Go-Back-N protocol.
Use the packaged `.exe` files for all transfers; Python is not needed on the
Windows computer that runs them.

## Run the Windows executables

1. Extract `GoBackN_Windows.zip`.
2. Keep `config.ini` in the same folder as `GoBackN.exe`.
3. Open two PowerShell windows in that folder.

For a simple first test, edit `config.ini` and set `ErrorRate=0` and
`LostRate=0`.

In the first PowerShell window, start the receiver:

```powershell
.\GoBackN.exe receive --output received.bin --listen-port 48888
```

In the second window, send a file:

```powershell
.\GoBackN.exe send --file C:\path\to\your-file.bin --remote-host 127.0.0.1 --remote-port 48888
```

Replace the example file path with the file you want to send. The received
file is saved as `received.bin` in the receiver's current folder. Logs are
created in a `logs` folder.

To confirm the transfer, compare the SHA-256 hashes:

```powershell
Get-FileHash C:\path\to\your-file.bin -Algorithm SHA256
Get-FileHash .\received.bin -Algorithm SHA256
```

The hashes should match. To create a 4 MiB test file in PowerShell:

```powershell
$testData = New-Object byte[] (4 * 1024 * 1024)
[System.IO.File]::WriteAllBytes("$PWD\sample-4mb.bin", $testData)
```

Then send `sample-4mb.bin` using the sender command above.

## Full-duplex transfer

Run one command on each host. Change the remote host address to the other
computer's IP address when the computers are on separate machines.

Host A:

```powershell
.\GoBackN.exe both --listen-port 48888 --remote-port 48889 --remote-host 192.168.1.20 --file a.bin --output from_b.bin
```

Host B:

```powershell
.\GoBackN.exe both --listen-port 48889 --remote-port 48888 --remote-host 192.168.1.10 --file b.bin --output from_a.bin
```

Replace the example IP addresses and file names as needed. Ensure the UDP
ports are allowed through the Windows firewall.

## Analyze transfer logs

Run this from the extracted application folder:

```powershell
.\GBNLogAnalyzer.exe .\logs --csv .\performance.csv
```

## Configuration options

Edit `config.ini` beside `GoBackN.exe`:

- `UDPPort`: default receiver UDP port
- `DataSize`: payload size in bytes (maximum 4096)
- `ErrorRate`: percentage of data packets randomly corrupted
- `LostRate`: percentage of data packets randomly lost
- `SWSize`: sender window size
- `InitSeqNo`: initial sequence number
- `SeqBits`: sequence-number size
- `Timeout`: timeout in milliseconds
- `RandomSeed`: reproducible simulation seed

The default error and loss rates simulate an unreliable network. Set both to
zero for an initial transfer check; increase them to exercise retransmission.

## Build the executables from source

This step is only needed to rebuild the application. It requires Python and
PyInstaller on the development computer; neither is needed to run the
prebuilt Windows executables.

From the project root:

```powershell
python -m pip install -r requirements-build.txt
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\package_windows.ps1
```

The script creates `dist\GoBackN_Windows.zip` and `dist\GoBackN_Source.zip`.
The executables are portable command-line programs, not a setup wizard.
