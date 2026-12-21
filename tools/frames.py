#!/usr/bin/env python3
"""Zerlegt einen Mitschnitt in Blöcke 0x84 ... 0x80 und wertet ihn aus.

Aufruf:
    tools/frames.py <datei> [--diff | --decode | --channels]

<datei> ist ein Rohmitschnitt (.bin) oder ein Hex-Textdump (.txt, z. B.
recherche/jokrug/.../PowerUpHexdump.txt). In Textdumps werden Zeilen, die kein Hex
sind, als Überschriften behandelt und bei der Ausgabe mit angezeigt.

Ohne weitere Option werden die Blöcke roh gezeigt, also MIT den ACK-Bytes (0x06)
zwischen den Nutzdaten, damit das Handshake-Muster sichtbar bleibt.

--diff      zeigt bei aufeinanderfolgenden Blöcken gleicher Länge nur geänderte Bytes.
--decode    entfernt die ACKs und zeigt pro Block die reinen Nutzdaten. Bytes
            außerhalb von Blöcken (z. B. ein einzelnes 0xC1 nach dem 0x80) und
            abgebrochene Blöcke werden eigens gekennzeichnet.
--channels  nimmt die dekodierten Blöcke als "Kanal/Wert"-Telegramme (Byte --key ist
            der Kanal, Byte --val der Wert) und zeigt nur, wann sich der Wert eines
            Kanals ändert, plus eine Zusammenfassung je Kanal.

Annahmen (aus dem jokrug-Dump abgeleitet, noch nicht an eigenen Mitschnitten geprüft):
nach jedem Byte außer 0x80 quittiert der Empfänger mit 0x06; ein 0x84 mitten im Block
beginnt einen neuen Block.
"""
import argparse
import bisect
import collections
import pathlib
import re

START, END, ACK = 0x84, 0x80, 0x06
HEXLINE = re.compile(r"([0-9A-Fa-f]{2})( [0-9A-Fa-f]{2})*")


def load(path: pathlib.Path):
    """Liefert (Bytes, Herkunft je Byte, Überschriften).

    Herkunft ist bei .txt die Zeilennummer, sonst der Byte-Offset.
    Überschriften sind {Zeilennummer: Text}, nur bei .txt gefüllt.
    """
    raw = path.read_bytes()
    if path.suffix.lower() != ".txt":
        return raw, list(range(len(raw))), {}
    data, origins, headings = bytearray(), [], {}
    for n, line in enumerate(raw.decode("utf-8", "replace").splitlines(), 1):
        s = line.strip()
        if not s:
            continue
        if HEXLINE.fullmatch(s):
            for tok in s.split():
                data.append(int(tok, 16))
                origins.append(n)
        else:
            headings[n] = s
    return bytes(data), origins, headings


def split_frames(data: bytes):
    """Rohansicht: Blöcke 0x84 ... 0x80 samt ACKs."""
    frames, cur, gap = [], None, bytearray()
    for b in data:
        if cur is None:
            if b == START:
                if gap:
                    frames.append(("zwischen", bytes(gap)))
                    gap = bytearray()
                cur = bytearray([b])
            else:
                gap.append(b)
        else:
            cur.append(b)
            if b == END:
                frames.append(("block", bytes(cur)))
                cur = None
    if cur:
        frames.append(("unvollständig", bytes(cur)))
    if gap:
        frames.append(("zwischen", bytes(gap)))
    return frames


def decode(data: bytes, origins):
    """Entfernt die ACKs. Liefert [(Art, Nutzdaten, Herkunft)].

    Art: "block" (84 ... 80), "abgebrochen" (neuer Start vor dem Ende),
    "unvollständig" (Ende der Daten), "zwischen" (Bytes außerhalb von Blöcken).
    """
    out = []
    cur, start, expect_ack = None, None, False
    stray, stray_at = bytearray(), None

    def flush_stray():
        nonlocal stray, stray_at
        if stray:
            out.append(("zwischen", bytes(stray), stray_at))
            stray, stray_at = bytearray(), None

    for b, o in zip(data, origins):
        if cur is None:
            if b == START:
                flush_stray()
                cur, start, expect_ack = [b], o, True
            else:
                if not stray:
                    stray_at = o
                stray.append(b)
            continue
        if expect_ack and b == ACK:
            expect_ack = False
            continue
        if b == START:
            out.append(("abgebrochen", bytes(cur), start))
            cur, start, expect_ack = [b], o, True
            continue
        cur.append(b)
        if b == END:
            out.append(("block", bytes(cur), start))
            cur, expect_ack = None, False
        else:
            expect_ack = True
    if cur:
        out.append(("unvollständig", bytes(cur), start))
    flush_stray()
    return out


class Labels:
    """Formatiert die Herkunft ("Zeile 12" / "Offset 340") und merkt Überschriften."""

    def __init__(self, headings, unit):
        self.lines = sorted(headings)
        self.headings = headings
        self.unit = unit
        self.shown = None

    def heading(self, origin):
        i = bisect.bisect_right(self.lines, origin) - 1
        return self.headings[self.lines[i]] if i >= 0 else None

    def header_if_new(self, origin):
        h = self.heading(origin)
        if h is not None and h != self.shown:
            self.shown = h
            return f"\n=== {h}"
        return None

    def pos(self, origin):
        return f"{self.unit} {origin:>6}"


def show_raw(data, diff):
    last = {}
    for i, (kind, fr) in enumerate(split_frames(data)):
        if diff and kind == "block" and len(fr) in last:
            prev = last[len(fr)]
            changes = [f"[{j}] {prev[j]:02x}->{fr[j]:02x}" for j in range(len(fr)) if fr[j] != prev[j]]
            print(f"{i:5} {kind:13} len={len(fr):4}  " + (" ".join(changes) if changes else "(unverändert)"))
        else:
            print(f"{i:5} {kind:13} len={len(fr):4}  {fr.hex(' ')}")
        if kind == "block":
            last[len(fr)] = fr


def show_decoded(items, labels):
    for kind, payload, origin in items:
        head = labels.header_if_new(origin)
        if head:
            print(head)
        print(f"{labels.pos(origin)}  {kind:13} len={len(payload):3}  {payload.hex(' ')}")


def show_channels(items, labels, key, val):
    last = {}
    seen = collections.defaultdict(collections.Counter)
    skipped = collections.Counter()
    for kind, payload, origin in items:
        if kind != "block" or len(payload) <= max(key, val):
            skipped[kind if kind != "block" else f"block len={len(payload)}"] += 1
            continue
        head = labels.header_if_new(origin)
        if head:
            print(head)
        k = payload[key]
        mid = payload[key + 1:val].hex(" ")     # Bytes zwischen Kanal und Wert
        v = payload[val]
        seen[k][(mid, v)] += 1
        if k not in last:
            print(f"{labels.pos(origin)}  Kanal {k:02X}: neu, {mid or '-'} / {v:02X}")
        elif last[k] != (mid, v):
            pm, pv = last[k]
            print(f"{labels.pos(origin)}  Kanal {k:02X}: {pv:02X} -> {v:02X}" + (f"   (Typ {pm} -> {mid})" if pm != mid else ""))
        last[k] = (mid, v)

    print("\n=== Zusammenfassung je Kanal")
    for k in sorted(seen):
        total = sum(seen[k].values())
        vals = ", ".join(f"{v:02X}x{n}" for (_, v), n in sorted(seen[k].items(), key=lambda kv: kv[0][1]))
        types = sorted({m for m, _ in seen[k]})
        print(f"  Kanal {k:02X}: {total:4} Telegramme, Typ {'/'.join(t or '-' for t in types)}, Werte: {vals}")
    if skipped:
        print("Nicht als Kanaltelegramm gewertet: " + ", ".join(f"{n}x {k}" for k, n in skipped.items()))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", type=pathlib.Path)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--diff", action="store_true")
    mode.add_argument("--decode", action="store_true")
    mode.add_argument("--channels", action="store_true")
    ap.add_argument("--key", type=int, default=3, help="Byte-Index des Kanals im dekodierten Block (Standard 3)")
    ap.add_argument("--val", type=int, default=5, help="Byte-Index des Werts im dekodierten Block (Standard 5)")
    args = ap.parse_args()

    data, origins, headings = load(args.file)
    if not (args.decode or args.channels):
        show_raw(data, args.diff)
        return
    labels = Labels(headings, "Zeile" if headings or args.file.suffix.lower() == ".txt" else "Offset")
    items = decode(data, origins)
    if args.decode:
        show_decoded(items, labels)
    else:
        show_channels(items, labels, args.key, args.val)


if __name__ == "__main__":
    main()
