#!/usr/bin/env python3
"""Zerlegt einen Mitschnitt in Telegramme (Adresse ... 0x80) und wertet ihn aus.

Aufruf:
    tools/frames.py <datei> [--diff | --decode | --channels]

<datei> ist ein Rohmitschnitt (.bin) oder ein Hex-Textdump (.txt, z. B.
recherche/jokrug/.../PowerUpHexdump.txt). In Textdumps werden Zeilen, die kein Hex
sind, als Überschriften behandelt und bei der Ausgabe mit angezeigt.

Ohne weitere Option werden die Telegramme roh gezeigt, also MIT den ACK-Bytes (0x06)
zwischen den Nutzdaten, damit das Handshake-Muster sichtbar bleibt.

--diff      zeigt bei aufeinanderfolgenden Telegrammen gleicher Länge nur geänderte Bytes.
--decode    entfernt die ACKs und zeigt pro Telegramm die reinen Nutzdaten samt
            Modulname. Bytes außerhalb von Telegrammen (z. B. ein einzelnes 0xC1 nach dem
            0x80) und abgebrochene Telegramme werden eigens gekennzeichnet.
--channels  nimmt die dekodierten Telegramme als "Register/Wert"-Telegramme (Byte --key
            ist das Register, Byte --val der Wert) und zeigt nur, wann sich der Wert
            eines Registers ändert, plus eine Zusammenfassung. Register werden je Modul
            getrennt geführt, bekannte tragen ihren Namen.

Telegramm (7 Bytes ohne ACKs):  ADR  0C 02  REG  TYP  WERT  80
ADR ist die Moduladresse: 0x84 Ofen, 0x88 Verdampfer, 0x90 Farbvision.

Herkunft der Angaben (NICHT von uns an einer Anlage geprüft):
- Aufbau, ACK nach jedem Byte außer 0x80: jokrug-Dump, soweit wir ihn ausgewertet haben.
- Moduladressen und Registernamen: Bericht von tomsa86 im jokrug-Issue #1
  (https://github.com/jokrug/SaunasteuerungRS485Protokoll/issues/1), vom 2026-12-21.
  Der Abgleich mit dem jokrug-Dump passt für Kanal 0A, 34, 30, 31 (Licht, Sternenhimmel,
  Temperaturen), Verdampfer und Farbvision kommen im Dump nicht vor.
Bekannte Grenze: Ein Datenbyte 0x80 wird als Telegrammende gewertet.
"""
import argparse
import bisect
import collections
import pathlib
import re

END, ACK = 0x80, 0x06
ADDRESSES = {0x84: "Ofen", 0x88: "Verdampfer", 0x90: "Farbvision"}
NORMAL_HEADER = (0x0C, 0x02)

# (Adresse, Register) -> Name. Quelle: tomsa86, siehe Docstring. Ungeprüft.
REGISTERS = {
    (0x84, 0x0A): "Kabinenbeleuchtung",
    (0x84, 0x34): "Sternenhimmel",
    (0x84, 0x30): "Ist-Temperatur",
    (0x84, 0x31): "Soll-Temperatur",
    (0x88, 0x40): "Feuchtestufe x10",
    (0x90, 0x50): "Farbwechselintervall",
    (0x90, 0x51): "Überblendungsdauer (Sekundenanteil)",
    (0x90, 0x52): "Überblendungsdauer (Minutenanteil)",
    (0x90, 0x53): "Intensität Rot",
    (0x90, 0x54): "Intensität Gelb",
    (0x90, 0x55): "Intensität Grün",
    (0x90, 0x56): "Intensität Blau",
    (0x90, 0x57): "Farbauswahl (Bitmaske)",
    (0x90, 0x5A): "Farbauswahl (Bitmaske)",
    (0x90, 0xFF): "Farbauswahl (Bitmaske)",
    # Heizungsstatus: von tomsa86 noch nicht entschlüsselt
    (0x84, 0x33): "ungeklärt (Heizung?)",
    (0x84, 0x42): "ungeklärt (Heizung?)",
    (0x88, 0x33): "ungeklärt (Heizung?)",
    (0x88, 0x42): "ungeklärt (Heizung?)",
}
UNITS = {(0x84, 0x30): "°C", (0x84, 0x31): "°C", (0x90, 0x50): "min"}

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
    """Rohansicht: Telegramme Adresse ... 0x80 samt ACKs."""
    frames, cur, gap = [], None, bytearray()
    for b in data:
        if cur is None:
            if b in ADDRESSES:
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

    Art: "block" (Adresse ... 80), "abgebrochen" (neuer Start vor dem Ende),
    "unvollständig" (Ende der Daten), "zwischen" (Bytes außerhalb von Telegrammen).

    Eine Moduladresse mitten im Telegramm zählt nur dann als neuer Start, wenn sie an
    zweiter Stelle steht (dort steht sonst der Header 0C/0D) oder wenn die Quittung
    davor fehlt. Folgt sie dagegen auf eine Quittung, ist es ein Datenbyte, etwa ein
    Messwert, der zufällig wie eine Adresse aussieht.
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
            if b in ADDRESSES:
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
        if b in ADDRESSES and (len(cur) == 1 or expect_ack):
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


def module_name(addr):
    return ADDRESSES.get(addr, f"{addr:02X}?")


def register_label(addr, header, reg):
    """Z. B. "Ofen 30 Ist-Temperatur" oder "Ofen 0A [Hdr 0D 01]"."""
    text = f"{module_name(addr)} {reg:02X}"
    if header != NORMAL_HEADER:
        return text + f" [Hdr {header[0]:02X} {header[1]:02X}]"
    name = REGISTERS.get((addr, reg))
    return f"{text} {name}" if name else text


def fmt_value(addr, header, reg, v):
    if header != NORMAL_HEADER:
        return f"{v:02X} ({v})"
    unit = UNITS.get((addr, reg))
    if (addr, reg) == (0x88, 0x40):
        return f"{v:02X} ({v}, Stufe {v / 10:g})"
    return f"{v:02X} ({v}{' ' + unit if unit else ''})"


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
        mod = f"[{module_name(payload[0])}]" if kind != "zwischen" else ""
        print(f"{labels.pos(origin)}  {kind:13} len={len(payload):3}  {mod:13} {payload.hex(' ')}")


def show_channels(items, labels, key, val):
    last = {}
    seen = collections.defaultdict(collections.Counter)
    skipped = collections.Counter()
    for kind, payload, origin in items:
        if kind != "block" or len(payload) <= max(key, val, 2):
            skipped[kind if kind != "block" else f"block len={len(payload)}"] += 1
            continue
        head = labels.header_if_new(origin)
        if head:
            print(head)
        addr, header = payload[0], (payload[1], payload[2])
        reg = payload[key]
        ident = (addr, header, reg)
        mid = payload[key + 1:val].hex(" ")     # Bytes zwischen Register und Wert
        v = payload[val]
        seen[ident][(mid, v)] += 1
        name = register_label(addr, header, reg)
        if ident not in last:
            print(f"{labels.pos(origin)}  {name}: neu, Typ {mid or '-'}, {fmt_value(addr, header, reg, v)}")
        elif last[ident] != (mid, v):
            pm, pv = last[ident]
            extra = f"   (Typ {pm} -> {mid})" if pm != mid else ""
            print(f"{labels.pos(origin)}  {name}: {fmt_value(addr, header, reg, pv)} -> {fmt_value(addr, header, reg, v)}{extra}")
        last[ident] = (mid, v)

    print("\n=== Zusammenfassung je Register (Namen nach tomsa86, ungeprüft)")
    for ident in sorted(seen):
        addr, header, reg = ident
        total = sum(seen[ident].values())
        vals = ", ".join(f"{v:02X}x{n}" for (_, v), n in sorted(seen[ident].items(), key=lambda kv: kv[0][1]))
        types = sorted({m for m, _ in seen[ident]})
        print(f"  {register_label(addr, header, reg)}: {total:4} Telegramme, Typ {'/'.join(t or '-' for t in types)}, Werte: {vals}")
    if skipped:
        print("Nicht als Registertelegramm gewertet: " + ", ".join(f"{n}x {k}" for k, n in skipped.items()))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", type=pathlib.Path)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--diff", action="store_true")
    mode.add_argument("--decode", action="store_true")
    mode.add_argument("--channels", action="store_true")
    ap.add_argument("--key", type=int, default=3, help="Byte-Index des Registers im dekodierten Telegramm (Standard 3)")
    ap.add_argument("--val", type=int, default=5, help="Byte-Index des Werts im dekodierten Telegramm (Standard 5)")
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
