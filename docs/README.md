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

## Recherche (Stand 2026-12-21)

Zu genau dieser Anlage (WEKA / Klein-Elektronik) gibt es öffentlich nur ein
Projekt: [jokrug/SaunasteuerungRS485Protokoll](https://github.com/jokrug/SaunasteuerungRS485Protokoll),
lokale Kopie unter `recherche/jokrug/`. Es enthält nur eine kurze README
(Stand Januar 2022; kein Code). Seit 2026-12-20 liegt dort außerdem der
Mitschnitt-Dump `PowerUpHexdump.txt` (Commit 36100f3), siehe unten. Aus der
README stammt:

- 38400 Baud 8N1, binäres Protokoll
- RJ10-Belegung: 1 Masse, 2/3 RS485, 4 +12 V
- Blöcke zu 117 und 40 Bytes, Start `0x84`, Ende `0x80` (`0x84` ist laut neueren
  Berichten die Moduladresse des Ofens, siehe „Protokollstand“)
- Der Sender schickt ein oder zwei Bytes, der Empfänger quittiert mit `0x06`
  (ACK). Die `0x80` wird nicht quittiert.

Der letzte Punkt wäre nur für ein späteres Senden wichtig (kein Ziel): Es ist ein
Byte-für-Byte-Dialog mit Quittungen und kein einfaches Telegramm. Einschleusen
oder Man-in-the-Middle wird dadurch zeitkritischer.

Weitere Treffer zum WEKA-Protokoll gibt es nicht. Eine Ausnahme ist der Bericht
von tomsa86 im Issue #1 von jokrug (2026-12-21): Er hat die Anlage mit einem
ESP32 am freien RJ10-Anschluss der Farbvision in Home Assistant eingebunden und
Module und Register entschlüsselt, siehe „Protokollstand“. Er bietet sein
Python-Skript, seinen Arduino-Code und seine Mitschnitte an, veröffentlicht hat
er sie bisher nicht. Die Foren-Threads zu „Sauna RS485“ betreffen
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

## Protokollstand (2026-12-21)

Quellen: der Dump von jokrug, den wir mit `tools/frames.py` selbst ausgewertet
haben (`recherche/jokrug/SaunasteuerungRS485Protokoll-main/PowerUpHexdump.txt`,
CC0, vier Überschriften: Power-Up, Switch on, Schalte Licht, Licht), und der
Bericht von **tomsa86** im
[Issue #1](https://github.com/jokrug/SaunasteuerungRS485Protokoll/issues/1)
vom 2026-12-21. Dessen Angaben haben wir **nicht** an einer eigenen Anlage
geprüft. Wo der Dump sie bestätigt, steht es dabei.

**Aufbau.** Nach dem Entfernen der ACKs (`06` nach jedem Byte außer `80`) sind
fast alle Telegramme 7 Bytes lang:

    ADR  0C 02  REG  TYP  WERT  80

- `ADR` ist die **Moduladresse**: `84` Ofen, `88` Verdampfer, `90` Farbvision
  (nach tomsa86). Das erste Byte ist also kein reines Startzeichen, wie die
  jokrug-README nahelegt. Im jokrug-Dump kommt nur `84` vor.
- `0C 02` ist der übliche Header. Beim Abschalten der Sauna kommen laut
  tomsa86 Telegramme mit `0D 01`, vielleicht interne Betriebszähler.
- `REG` ist das Register, `WERT` der Wert dazu.
- `TYP` (`0F` oder `0E`) hängt vom Register ab, nicht vom Wert. Im Dump passt
  das zu tomsa86s Tabelle. Eine Prüfsumme ist nicht zu erkennen.
- Die Telegramme laufen reihum und wiederholen sich ständig. Das sieht nach
  zyklischem Statusbetrieb aus, nicht nach einzelnen Befehlen.

**Register nach tomsa86** (alle Angaben hexadezimal):

| Modul | REG | TYP | Bedeutung | Im jokrug-Dump |
|---|---|---|---|---|
| Ofen | 0A | 0F | Kabinenbeleuchtung | passt: wechselt `00`/`02` |
| Ofen | 34 | 0F | Sternenhimmel | passt: wechselt `00`/`02` |
| Ofen | 30 | 0E | Ist-Temperatur in °C | passt: `12`/`13` = 18/19 °C |
| Ofen | 31 | 0F | Soll-Temperatur in °C | passt: `23` = 35 °C |
| Verdampfer | 40 | 0F | Feuchtestufe × 10 (Stufe 1–10 → 10–100) | nicht im Dump |
| Farbvision | 50 | 0F | Farbwechselintervall in Minuten | nicht im Dump |
| Farbvision | 51 / 52 | 0F | Überblendungsdauer, Sekunden- / Minutenanteil (51 zählt bis 59, dann 52 +1) | nicht im Dump |
| Farbvision | 53–56 | 0E | Intensität Rot / Gelb / Grün / Blau, Wert 0–40 | nicht im Dump |
| Farbvision | 57, 5A, FF | 0F | Farbauswahl als Bitmaske (vermutet: `01` Rot, `02` Gelb, `04` Grün, `08` Blau, `10` Weiß) | nicht im Dump |

**Noch offen**

- **Heizungsstatus:** tomsa86 sieht, dass sich die Register `33` und `42` bei
  Ofen und Verdampfer gegenseitig beeinflussen, vermutlich die Abstimmung
  zwischen beiden. Im Dump steht Ofen `33` auf `02` und `42` auf `00`.
- **Restlaufzeit der Sauna:** Laut tomsa86 ändert sich beim Verkürzen der
  Laufzeit nichts im Mitschnitt, der Timer liegt vermutlich in der
  Bedieneinheit. Das heißt, die Restlaufzeit ist über den Bus wohl nicht
  lesbar.
- **Weitere Register im Dump ohne bekannte Bedeutung:** Ofen `08` (`02` im
  Standby, `04` nach dem Einschalten, im Lichtbetrieb `02`/`09`), `09` (`05`),
  `32` (`FF`), `39` (`0A`, dann `32`), `3F` (`00`). Mit Home Assistant als Ziel
  sind sie interessant, falls dort z. B. der Ofenstatus steckt.

**Auffälligkeiten im Dump**

- Nach dem Telegramm `3F 0E 00` folgt im Lichtbetrieb ein einzelnes Byte `C1`
  hinter dem `80`.
- Zeile 389 enthält 72 Bytes Müll mit gesetzten Highbits (`CE C6 EF …`) sowie
  `84 06 84 06 … 1A 1A`. Vermutlich Kollision oder Störung, vielleicht eine
  andere Baudrate.
- Am Anfang steht ein einzelnes `FF`.

**Grenzen des Dumps**

- Keine Zeitstempel, also kein Timing.
- Keine Angabe, wer sendet und wer quittiert.
- Nur Telegramme an den Ofen (`84`), keine an Verdampfer oder Farbvision.
- Die 117- und 40-Byte-Blöcke aus der jokrug-README kommen nicht vor. Entweder
  gehören sie zu einer anderen Situation, oder die README beschreibt etwas
  anderes.
- Kommentiert sind nur die vier Abschnitte, nicht einzelne Bedienschritte.

Folgerung für unsere Mitschnitte: Zeitstempel mitschreiben (macht `capture.py`
schon) und bei jeder Bedienung eine Markierung setzen. Alle Angaben von
tomsa86 sind erst bestätigt, wenn sie sich an eigenen Mitschnitten
wiederfinden.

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
