#!/usr/bin/env python3
"""Zeichnet die Rohbytes vom Sauna-Sniffer (ESPHome stream_server) auf.

Aufruf:
    tools/capture.py <host> [--port 6638] [--name bezeichnung]

Schreibt zwei Dateien nach captures/:
    <zeit>_<name>.bin   reine Rohbytes
    <zeit>_<name>.tsv   Zeitstempel (s seit Start) + Hex je empfangenem Paket
Während der Aufnahme kann man mit ENTER eine Markierung setzen (z. B. "jetzt Licht an"),
die in die .tsv geschrieben wird. Beenden mit Strg+C.
"""
import argparse
import datetime
import pathlib
import selectors
import socket
import sys
import time

CAPTURES = pathlib.Path(__file__).resolve().parent.parent / "captures"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("host")
    ap.add_argument("--port", type=int, default=6638)
    ap.add_argument("--name", default="mitschnitt")
    args = ap.parse_args()

    CAPTURES.mkdir(exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    base = CAPTURES / f"{stamp}_{args.name}"
    sock = socket.create_connection((args.host, args.port), timeout=10)
    sock.setblocking(False)

    sel = selectors.DefaultSelector()
    sel.register(sock, selectors.EVENT_READ, "sock")
    interactive = sys.stdin.isatty()
    if interactive:
        sel.register(sys.stdin, selectors.EVENT_READ, "stdin")

    t0 = time.monotonic()
    total = 0
    print(f"Aufnahme nach {base}.bin/.tsv – ENTER setzt eine Markierung, Strg+C beendet.")
    with open(f"{base}.bin", "wb") as fbin, open(f"{base}.tsv", "w") as ftsv:
        try:
            while True:
                for key, _ in sel.select(timeout=1.0):
                    t = time.monotonic() - t0
                    if key.data == "sock":
                        data = sock.recv(4096)
                        if not data:
                            print("\nVerbindung vom ESP32 getrennt.")
                            return
                        fbin.write(data)
                        ftsv.write(f"{t:.4f}\t{data.hex(' ')}\n")
                        total += len(data)
                        print(f"\r{total} Bytes", end="", flush=True)
                    else:
                        note = sys.stdin.readline().strip() or "MARKE"
                        ftsv.write(f"{t:.4f}\t# {note}\n")
                        print(f"\nMarkierung bei {t:.1f}s: {note}")
                ftsv.flush()
                fbin.flush()
        except KeyboardInterrupt:
            print(f"\nBeendet, {total} Bytes aufgezeichnet.")


if __name__ == "__main__":
    main()
