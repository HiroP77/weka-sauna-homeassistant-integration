# Weka Sauna HomeAssistant Integration

Ziel dieses Projekts ist es, den **Status** einer Sauna mit dem **WEKA IR/Sauna/Farblicht-Modulsystem**
(Bedieneinheit MS-BD1, Ofensteuerung MS-OS1, Verdampfer MS-VD1, Farbvision MS-FV1;
Elektronik von Klein-Elektronik) in **Home Assistant anzuzeigen**, zum Beispiel
Temperatur, Licht sowie Ofen- und Verdampferstatus. Eine **Steuerung** der Sauna
ist bewusst **kein Ziel**: Der Sniffer liest den Bus nur mit und sendet nichts.

**Stand: früh.** Das Protokoll des RS485-Busses ist nur teilweise bekannt, und
die Firmware ist noch nicht an einer echten Anlage getestet. Es gibt bisher
keine eigenen Mitschnitte. Aktuell besteht das Projekt aus:

- einer **passiven Sniffer-Firmware** (ESPHome, M5Stack Atom mit Tail485), die nur
  mithört und nichts auf den Bus sendet,
- Werkzeugen zum Aufzeichnen und Auswerten der Mitschnitte,
- Notizen zum Bus und eine erste Auswertung eines fremden Mitschnitts.

## Entstehung

Dieses Projekt entsteht **mit massiver Unterstützung von
[Claude Code](https://claude.com/claude-code)** (KI-Assistent von Anthropic). Der
Bus der Steuerung ist vom Hersteller nicht dokumentiert und muss sehr aufwändig per
Reverse Engineering entschlüsselt werden. Claude Code hilft dabei bei der Recherche,
bei der Auswertung der Mitschnitte sowie bei Firmware, Werkzeugen und Dokumentation.
Alle Annahmen zum Protokoll gelten deshalb erst dann als belegt, wenn sie sich an
Mitschnitten einer echten Anlage bestätigt haben.

## Inhalt

| Ordner | Inhalt |
|---|---|
| `firmware/` | ESPHome-Konfiguration des Sniffers (`sauna-sniffer.yaml`). `secrets.yaml.example` nach `secrets.yaml` kopieren und ausfüllen. |
| `tools/capture.py` | Zeichnet die Rohbytes vom Sniffer per TCP auf, mit Zeitstempeln und Markierungen per ENTER. |
| `tools/frames.py` | Zerlegt Mitschnitte in Telegramme, entfernt die Quittungen und zeigt, wann sich welcher Kanal ändert. |
| `docs/README.md` | Projektnotizen: Bus und Verkabelung, Recherche, Auswertung, offene Fragen. |
| `recherche/` | Kopie von [jokrug/SaunasteuerungRS485Protokoll](https://github.com/jokrug/SaunasteuerungRS485Protokoll) (CC0) mit seinem Mitschnitt-Dump. |

## Benutzung

```bash
# Firmware bauen und auf den Atom flashen
cd firmware && cp secrets.yaml.example secrets.yaml   # ausfüllen
esphome run sauna-sniffer.yaml

# Mitschnitt aufnehmen (Markierungen mit ENTER, Ende mit Strg+C)
tools/capture.py <ip-des-atom> --name licht-an

# Auswerten
tools/frames.py captures/<datei>.bin --channels
```

## Wichtige Hinweise

- **Netzspannung ist lebensgefährlich.** Dieses Projekt arbeitet ausschließlich an der
  Kleinspannungs-Busleitung (RJ10, RS485). Arbeiten an der Steuerung, am Ofen und am
  Netzanschluss gehören in die Hände einer Elektrofachkraft.
- Die Firmware sendet absichtlich **nichts** auf den Bus. Eigene Eingriffe in
  die Kommunikation können die Steuerung stören, auch Sicherheitsfunktionen wie die
  Temperaturüberwachung. Benutzung auf eigene Gefahr.
- Das Projekt steht in keiner Verbindung zu WEKA oder Klein-Elektronik.

## Mitmachen

Wer die gleiche Anlage hat, kann helfen: Mitschnitte (mit Notiz, was an der
Bedieneinheit gerade geändert wurde) sind der wertvollste Beitrag. Fragen und
Ergebnisse gern als Issue.

## Lizenz

[MIT](LICENSE) für Firmware und Werkzeuge. Der Ordner `recherche/jokrug/` steht
unter CC0 (siehe dortige Lizenzdatei).
