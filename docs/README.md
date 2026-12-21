# Projektnotizen

## Herstelleranleitungen (nicht im Repo)

Die Anleitungen des WEKA IR/Sauna/Farblicht-Modulsystems sind urheberrechtlich
geschützt und liegen deshalb nicht in diesem Repository. Zum Nachlesen:

| Gerät | Art.-Nr. | Anleitung |
|---|---|---|
| Ofensteuerung MS-OS1 | 500.0630.12.00 | [manualslib.de](https://www.manualslib.de/manual/1527181/Weka-Ms-Os1.html) |
| Farbvisionen MS-FV1 | 500.0630.14.00 | [manualslib.de](https://www.manualslib.de/manual/480885/Weka-Ms-Fv1.html) |
| Bedieneinheit MS-BD1 | 500.0630.10.00 | [manualslib.de](https://www.manualslib.de/manual/156745/Weka-Ms-Bd1.html) |
| Verdampfersteuerung MS-VD1 | 500.0630.13.00 | kein Link bekannt (Dokument 800.0286.01.79, Art.-Nr. 26-0349-B) |

## Ziel

Der Zustand der Sauna soll in Home Assistant **angezeigt** werden. Eine
**Steuerung** der Sauna über Home Assistant ist ausdrücklich **kein Ziel**: Der
Sniffer bleibt rein passiv und sendet nichts auf den Bus.

Geplante Anzeigen (nur lesend):

- Ofen: Ist-Temperatur, Soll-Temperatur, Ofen an/aus (der Heizungsstatus ist
  noch nicht entschlüsselt), Betriebsart
- Verdampfer: Feuchtestufe, Status
- Farbvision: aktive Einstellungen (Farben, Intervall)
- Licht: an/aus
- Sonstiges: Fehlermeldungen, Betriebsstunden

Ob sich alles davon auf dem Bus mitlesen lässt, ist offen. Laut einem Bericht im
jokrug-Issue steht z. B. die Restlaufzeit nicht auf dem Bus, weil die
Bedieneinheit den Timer selbst führt.

## Bus und Verkabelung

- Bus: RS485 (laut jokrug-Recherche 38400 Baud 8N1)
- Kette: Bedieneinheit → Ofensteuerung → Verdampfer → Farbvision
- Jedes Gerät hat zwei Busbuchsen. Die Anleitung nennt sie „RJ45“, auf den
  Bildern und laut jokrug sind es aber 4-polige RJ10-Buchsen. Belegung nach
  jokrug: 1 Masse, 2/3 RS485, 4 +12 V.
- Busabschluss: Am ersten und am letzten Gerät (Bedieneinheit, Farbvision)
  steckt der rote Jumper. An diesen beiden Geräten ist je eine Buchse frei,
  die freie Buchse an der Farbvision (Kabinendach) eignet sich für den Sniffer.
- Die Bedieneinheit wird über den Bus mit 10 V DC versorgt. Diese Spannung
  nicht ungeprüft an den Atom legen. Vor dem Anschließen der Tail485 prüfen,
  ob sie einen eigenen Abschlusswiderstand hat (kein dritter Abschluss!).

## Recherche (Stand 2026-12-17)

Zu genau dieser Anlage (WEKA / Klein-Elektronik) gibt es öffentlich nur ein
Projekt: [jokrug/SaunasteuerungRS485Protokoll](https://github.com/jokrug/SaunasteuerungRS485Protokoll),
lokale Kopie unter `recherche/jokrug/`. Es enthält nur eine kurze README
(Stand Januar 2022; kein Code). Seit 2026-12-20 liegt dort außerdem der
Mitschnitt-Dump `PowerUpHexdump.txt` (Commit 36100f3), siehe unten. Aus der
README stammt:

- 38400 Baud 8N1, binäres Protokoll
- RJ10-Belegung: 1 Masse, 2/3 RS485, 4 +12 V
- Blöcke zu 117 und 40 Bytes, Start `0x84`, Ende `0x80`
- Der Sender schickt ein oder zwei Bytes, der Empfänger quittiert mit `0x06`
  (ACK). Die `0x80` wird nicht quittiert.

Der letzte Punkt wäre nur für ein späteres Senden wichtig (kein Ziel): Es ist ein
Byte-für-Byte-Dialog mit Quittungen und kein einfaches Telegramm. Einschleusen
oder Man-in-the-Middle wird dadurch zeitkritischer.

Weitere Treffer zum WEKA-Protokoll gibt es nicht, auch keine
Home-Assistant-Integration. Die Foren-Threads zu „Sauna RS485“ betreffen
Sentiotec/Abatec mit einem offiziellen Textprotokoll und helfen hier nicht.

Brauchbar als Vorlage für die Firmware:

- [tesu84/esphome-sauna360](https://github.com/tesu84/esphome-sauna360):
  ESPHome-RS485-Gateway für Sauna360 (Tylö/Helo) auf M5Stack AtomS3 Lite mit
  Tail485, also fast unsere Hardware.
- [f-io/esphome-tylo](https://github.com/f-io/esphome-tylo):
  ESPHome-Integration für Tylö/Helo über RS485, mit Thermostat, Licht usw. als
  Home-Assistant-Entitäten.

## Hinweise zum Entschlüsseln

Wertebereiche aus der Bedieneinheit-Anleitung, nach denen wir in den
Mitschnitten suchen können:

- Sauna: Temperatur 30–110 °C (Bio-Sauna 30–60 °C), Dauer 0:00–6:00 h,
  Vorwahlzeit 0:00–24:00 h
- Verdampfer: Feuchtestufe 1–10, Kurzzeitbetrieb (15 min höchste Stufe)
- Farbvision: Farbzeit 1–10 min, Farbwechselzeit 0,1–10 min,
  Farben rot/gelb/grün/blau/weiß einzeln an oder aus
- Licht an/aus, Benutzerprofile 1–10 plus „letzter Benutzer“
- Fehlercodes `GG-FF-NNN`:
  - Gerät: IR, SA (Sauna), VD (Verdampfer), FV (Farbvision), FL (Farblicht)
  - Fehler: TB/TK (Temperaturfühler Kabelbruch/Kurzschluss),
    FB/FK (Folienfühler, nur IR), SU (Sicherheitskreis unterbrochen),
    KK (Kommunikationsfehler)
  - NNN: Fehlerhäufigkeit 0–255
- Bei Störungen zeigt die Bedieneinheit pro Gerät auch Betriebsstunden und
  Anwendungszahl an. Diese Werte laufen also vermutlich auch über den Bus.

## Auswertung des jokrug-Dumps (2026-12-21)

Datei: `recherche/jokrug/SaunasteuerungRS485Protokoll-main/PowerUpHexdump.txt`
(CC0, 467 Zeilen, vier Überschriften: Power-Up, Switch on, Schalte Licht, Licht).
Ausgewertet mit `tools/frames.py --decode` und `--channels`.

**Aufbau.** Nach dem Entfernen der ACKs (`06` nach jedem Byte außer `80`) sind
fast alle Telegramme 7 Bytes lang:

    84  0C 02  KK  0F|0E  WW  80

- `0C 02` ist immer gleich.
- `KK` ist ein Kanal oder Register (08, 09, 0A, 30–34, 39, 3F, 42), `WW` der
  Wert dazu.
- Das Byte `0F`/`0E` hängt nur vom Kanal ab, nicht vom Wert (`0E` bei 30, 33,
  3F, sonst `0F`). Eine Prüfsumme ist nicht zu erkennen.
- Die Telegramme laufen reihum und wiederholen sich ständig. Das sieht nach
  zyklischem Statusbetrieb aus, nicht nach einzelnen Befehlen.

**Welche Kanäle wann auftauchen**

| Zustand | Kanäle im Umlauf |
|---|---|
| Power-Up / Standby | 08, 0A, 34 |
| „Switch on“ | zusätzlich 09, 39, 3F |
| „Schalte Licht“ / „Licht“ | zusätzlich 30, 31, 32, 33, 42 |

Beobachtete Werte: Kanal 08 steht im Standby auf `02`, nach dem Einschalten auf
`04`, im Lichtbetrieb wechselt er zwischen `02` und `09`. Kanal 34 und 0A
wechseln zwischen `00` und `02`. Kanal 32 steht auf `FF`, Kanal 31 auf `23`.
Was die Werte bedeuten, ist **nicht belegt**. Dass `FF` eine Helligkeit ist und
30–33 zur Farbvision gehören, ist nur eine Vermutung.

**Auffälligkeiten**

- Nach dem Telegramm `3F 0E 00` folgt im Lichtbetrieb ein einzelnes Byte `C1`
  hinter dem `80`.
- Zeile 389 enthält 72 Bytes Müll mit gesetzten Highbits (`CE C6 EF …`) sowie
  `84 06 84 06 … 1A 1A`. Vermutlich Kollision oder Störung, vielleicht eine
  andere Baudrate.
- Am Anfang steht ein einzelnes `FF`.

**Grenzen des Dumps**

- Keine Zeitstempel, also kein Timing.
- Keine Angabe, wer sendet und wer quittiert.
- Die 117- und 40-Byte-Blöcke aus der jokrug-README kommen nicht vor. Entweder
  gehören sie zu einer anderen Situation, oder die README beschreibt etwas
  anderes.
- Kommentiert sind nur die vier Abschnitte, nicht einzelne Bedienschritte.

Folgerung für unsere Mitschnitte: Zeitstempel mitschreiben (macht `capture.py`
schon) und bei jeder Bedienung eine Markierung setzen. Die Annahmen oben sind
erst bestätigt, wenn sie sich an eigenen Mitschnitten wiederfinden.

## Zurückgestellt: Steuern und Display-Synchronisation

**Entscheidung:** Es wird nur angezeigt, nicht gesteuert. Damit entfällt die
Frage, wie die Bedieneinheit nach Befehlen synchron bleibt. Der folgende
Abschnitt bleibt als Notiz stehen, falls das Ziel sich später ändert.

Auch beim reinen Mitlesen muss der Atom elektrisch gar nicht senden können. Ein
Teilnehmer im jokrug-Issue weist auf eine hardwareseitige Sendesperre hin. Bei
der Tail485 ist noch zu prüfen, ob die Sendefreigabe sicher aus ist.

Falls später doch gesteuert werden soll:

Wenn der ESP Befehle auf den Bus gäbe, müsste die Bedieneinheit danach
denselben Stand anzeigen wie die Module. Sonst laufen Display und tatsächlicher
Zustand auseinander.

Die Bedieneinheit ist nach den Anleitungen vermutlich das Gehirn der Anlage:
Sie sucht die Geräte, speichert Benutzerprofile, zählt die Vorwahlzeit herunter
und schickt sehr wahrscheinlich regelmäßig Sollwerte an die Module. Ein
Befehl, den wir direkt an ein Modul schicken, wird dann im Display nicht
angezeigt und im nächsten Zyklus womöglich wieder überschrieben.

### Was der Sniffer klären muss

- Wer ist Master? Fragt die Bedieneinheit die Module reihum ab?
- Schickt die Bedieneinheit Sollwerte oder nur Befehle? Melden die Module ihren
  Zustand zurück (Ist-Temperatur, Sollwert, Relais an/aus)?
- Zeigt das Display seinen eigenen Stand oder das, was die Module
  zurückmelden?

Vorgehen für die ersten Mitschnitte: Nacheinander einzelne Werte an der
Bedieneinheit ändern, jeweils mit Zeitstempel notieren, und beobachten, welche
Bytes in welche Richtung mitwandern.

### Mögliche Wege

| Ansatz | Vorteil | Nachteil |
|---|---|---|
| Tasten nachbilden (z. B. Optokoppler parallel zu den Tasten der Bedieneinheit) | Bedieneinheit bleibt maßgeblich, Display stimmt immer | Hardware-Eingriff, langsam, Menüs müssen durchgeklickt werden |
| Telegramme senden, die die Bedieneinheit übernimmt | Sauber, kein Hardware-Eingriff | Geht nur, wenn das Protokoll das hergibt |
| ESP als Man-in-the-Middle mit zwei RS485-Anschlüssen | Volle Kontrolle, beide Seiten sehen einen stimmigen Zustand | Aufwendig, Fehler betreffen die ganze Anlage |
| Bedieneinheit ersetzen (ESP wird Master) | Am einfachsten zu steuern | Display fällt weg oder muss nachgebaut werden |
