# Dante-IP-Protokolle: Steuerung und Metering

Stand: 21.11.2026. Diese Übersicht trennt Audinates veröffentlichte Dante-Ports von der konkreten Implementierung im lokalen `netaudio`-Fork. Ein Port allein bestimmt nicht, ob ein Paket Unicast oder Multicast ist: Dafür sind Ziel-IP **und** Zielport maßgeblich.

## Kurzfassung

- Dante-Steuerung und Monitoring laufen überwiegend über **UDP/IPv4**. Für bestimmte Software- und DDM-Funktionen kommt TCP hinzu.
- **Unicast** geht an die IP eines einzelnen Geräts bzw. Controllers. **Multicast** geht an eine Gruppen-IP und wird von den Empfängern dieser Gruppe verarbeitet.
- Die wichtigsten Multicast-Ziele für Discovery, Clock und Control/Monitoring sind `224.0.0.251:5353`, `224.0.1.129–132:319/320` und `224.0.0.230–233:8700–8708`.
- „Dante Metering“ bezeichnet mehrere Wege: Audinates Tabelle führt den Controller-Metering-Port **UDP 8751 als Unicast** (von FPGA-basierten Geräten). Der `netaudio`-Fork verwendet für den hier beobachteten NetIO-Pfad standardmäßig Empfängerport **UDP 8752** und sendet dem Gerät eine konkrete Empfänger-IP und Portnummer. Sein Socket tritt zusätzlich der Gruppe `224.0.0.231` bei; allein daraus lässt sich nicht ableiten, dass reale Geräte den detaillierten Meterstream als Multicast senden. Das Verhalten eines Fork-Testsenders ist nicht auf eine echte Dante Virtual Soundcard (DVS/VSC) übertragbar: Laut Nutzer verwendet die DVS in diesem Aufbau nicht UDP 8752; ihr tatsächlicher Metering-Port ist separat zu ermitteln. Ein weiterer passiver Signalpräsenz-Weg steckt in Heartbeat-Multicast auf `224.0.0.233:8708`.

## 1. Discovery und grundlegende Netzfunktionen

| Funktion / Protokoll | Transport und Ziel | Art | Zweck / Hinweise |
|---|---|---|---|
| mDNS / DNS-SD | UDP `5353`, Gruppe `224.0.0.251` | Multicast, link-local | Findet Dante-Geräte und ihre angebotenen Dienste. Die Geräte veröffentlichen dabei unter anderem IP-Adresse und Dienstport. |
| DNS-SD über normales DNS | DNS, üblicherweise UDP/TCP `53` | Unicast | Optional für geroutete Netze und Dante Domain Manager (DDM), wenn DDM über DNS-SRV/TXT-Einträge gefunden wird. Kein Dante-spezifischer Media-Port. |
| PTP / IEEE 1588 | UDP `319` (Event), UDP `320` (General), Gruppen `224.0.1.129–224.0.1.132` | Multicast; mit DDM auch Unicast | Dante-Taktsynchronisation. Dante verwendet standardmäßig PTPv1; AES67/RTP-Konfigurationen können zusätzlich PTPv2 verwenden. Follower können je nach Konfiguration Unicast-Delay-Requests senden. |
| IGMP | IP-Protokoll IGMP, kein TCP-/UDP-Port | Multicast-Verwaltung | Verwaltet den Beitritt zu Multicast-Gruppen. IGMP-Snooping/Querier ist vor allem bei vielen Multicast-Flows oder gemeinsam genutzten Netzen relevant. |

## 2. Dante-Steuerung und Monitoring

### Audinate-veröffentlichte allgemeine Ports

| Funktion | Protokoll / Port | Ziel | Art | Zweck / Hinweise |
|---|---|---|---|---|
| Multicast Control & Monitoring | UDP `8700–8708` | `224.0.0.230–224.0.0.233` | Multicast | Audinates allgemeiner Bereich für Control- und Monitoring-Multicast. Nicht jede Kombination aus Gruppenadresse und Port muss in jedem Gerät oder jeder Firmware aktiv sein. |
| Audio Control | UDP `4440`, `4444`, `4455` | Geräte-IP | Unicast | Geräte- und Routing-Steuerung. Der konkrete ARC-/Dienstport kann über Discovery angekündigt werden; `4440` ist häufig, aber nicht als universeller Port für jedes Gerät anzunehmen. |
| Control & Monitoring | UDP `8800` | Geräte-IP | Unicast | Allgemeine direkte Control-/Monitoring-Kommunikation; Audinate kennzeichnet diese Angabe als nicht für DVS 4.0 und Dante Via. |
| Controller Metering von FPGA-Geräten | UDP `8751` | Controller-IP | Unicast | Audinate bezeichnet dies ausdrücklich als Dante-Controller-Metering-Port von FPGA-basierten Geräten. Nicht mit dem Multicast-Listener des `netaudio`-Forks verwechseln. |
| PTP-Logging (optional) | UDP `9998` | `239.254.3.3` | Multicast | PTP-Protokoll-Logging, sofern aktiviert. |
| Logging (optional) | UDP `9998` | `239.254.1.1`, `239.254.44.44` | Multicast | Dante-Logging-Gruppen, sofern von Gerät/Software verwendet. |

### Häufige direkte Dienste im lokalen `netaudio`-Fork

Der Fork verwendet und interpretiert einzelne Ports gezielter. Das ist hilfreich für Paketmitschnitte, aber nicht jede Bezeichnung ist eine allgemeine Audinate-Spezifikation.

| Funktion im Fork | Protokoll / Ziel | Art | Im Fork verwendete Bedeutung |
|---|---|---|---|
| ARC / Routing | UDP, meist Geräte-IP:`4440`; sekundärer ARC-Port `4455` | Unicast | Routing, Kanalabfragen, Subscriptions und weitere Gerätebefehle. Der Fork liest den tatsächlichen ARC-Port aus der Discovery. |
| Settings / Conmon | UDP Geräte-IP:`8700` | Unicast | Geräteabfragen und -einstellungen. Derselbe UDP-Portbereich `8700–8708` wird von Audinate zugleich für Multicast Control/Monitoring aufgeführt; entscheidend ist daher auch die Ziel-IP. |
| Informations-/Änderungs-Meldungen | UDP `224.0.0.231:8702` | Multicast | Im Fork empfangene Geräte- und Konfigurationsmeldungen. |
| Heartbeat / passive Präsenz | UDP `224.0.0.233:8708` | Multicast | Im Fork für Gerätepräsenz und Heartbeat-Records verwendet. Enthaltene Signalpräsenz kann als passives Metering angezeigt werden. |
| CMC-Steuerung / Metering-Start | UDP an den vom Gerät angekündigten CMC-Dienst; häufig Geräte-IP:`8800` | Unicast | Der Fork sendet hier den Start-/Stop-Befehl für detailliertes Metering und übergibt die lokale Empfänger-IP und den Empfängerport. Der angekündigte Dienstport ist maßgeblich. |

## 3. Metering: die drei zu unterscheidenden Wege

| Metering-Weg | Transport | Ziel / Port | Art | Was ankommt |
|---|---|---|---|---|
| Audinate Dante Controller Metering (FPGA-Geräte) | UDP `8751` | Controller-IP, Port `8751` | Unicast | Metering-Datagramme von FPGA-basierten Geräten. Das ist die offizielle Tabellenangabe für UDP/8751. |
| Passives Signal Presence im `netaudio`-Fork | UDP `8708` | `224.0.0.233:8708` | Multicast | Signalpräsenz-Records in Heartbeat-/Monitoring-Paketen; nicht identisch mit dem detaillierten Meterstream. |
| Detailliertes Metering im beobachteten NetIO-Pfad | UDP, Standard-Empfängerport `8752` | Empfänger-IP:`8752`; zusätzlich Multicast-Mitgliedschaft `224.0.0.231:8752` | Für die NetIO wurde im Mitschnitt Unicast an die Mac-IP:`8752` beobachtet; Listener kann zusätzlich Multicast empfangen | Kanalbezogene TX-/RX-Pegel. Der Fork sendet zunächst einen CMC-Metering-Startbefehl per Unicast an das Gerät und nennt dabei Empfänger-IP und Port. Diese Zuordnung gilt nicht automatisch für DVS/VSC. |

### Details zum Fork-Meterstream

- Im Fork ist `8752` der Standard-Empfängerport für detailliertes Metering. Er kann über `NETAUDIO_METERING_PORT` bzw. die Monitoring-Port-Einstellung geändert werden; im privaten Lauf wählt der Fork einen freien lokalen Port.
- Die Metering-Start-/Stop-Anforderung verwendet im Fork CMC (`PROTOCOL_CMC`, Opcode `0x3010`). Die Anforderung selbst ist Unicast zum Gerät. Der zurückkommende Meterstream ist davon getrennt.
- Die Anforderung übergibt eine konkrete Empfänger-IPv4-Adresse und den Empfängerport. Der virtuelle Dante-Sender des Forks schickt die Frames als UDP-Unicast an genau diese Adresse und diesen Port.
- Der reale Empfangs-Socket tritt außerdem `224.0.0.231` bei. Das ermöglicht Multicast-Empfang auf demselben Port, beweist aber nicht, dass jedes echte Dante-Gerät den detaillierten Stream an diese Gruppenadresse sendet. Bei Hardware entscheidet der im Mitschnitt sichtbare Ziel-IP-Wert: normale Host-IP = Unicast; `224.0.0.231` = Multicast.
- In `packages/netaudio/src/netaudio/capture/fact.py` steht derzeit eine Tabelle, die UDP `8751` als Multicast-Metering bezeichnet. Das widerspricht Audinates veröffentlichter Einstufung von `8751` als Unicast. Die Zeile ist wahrscheinlich veraltet oder falsch beschriftet.

### Dante Virtual Soundcard (DVS/VSC)

- DVS ist eine Software-Dante-Schnittstelle, kein FPGA-Gerät. Audinate grenzt UDP `8751` ausdrücklich auf Metering **von FPGA-basierten Geräten** ein; daher sollte man diesen Port nicht automatisch als DVS-Meterdaten-Port annehmen.
- Audinates aktuelle Porttabelle nennt für DVS eigene Unicast-Control-/Monitoring-Ports: extern UDP `38800` und `38700–38708`; intern UDP `8850`, `38900` und `8899`. Sie benennt aber keinen davon ausdrücklich als den einzelnen Port für detaillierte Meterframes.
- Im Fork-Fixture für „Dante Virtual Soundcard Windows“ veröffentlicht der VSC-Dienst `_netaudio-cmc._udp.local.` den Port UDP `38800`. Der Fork sendet den detaillierten Metering-Start über den entdeckten CMC-Dienst und übergibt darin die Empfänger-IPv4-Adresse sowie den konfigurierten Empfängerport (standardmäßig UDP `8752`).
- Der virtuelle Dante-Sender im Fork schickt seine Test-Meterframes als Unicast an die übergebene IP:Port-Kombination. Das beschreibt den Testsender, nicht den Metering-Port einer realen DVS.
- **Befund für diesen Aufbau:** Laut Nutzer läuft das Metering der echten Dante VSC/DVS nicht über UDP `8752`. Der konkrete Zielport ist hier noch nicht dokumentiert und muss separat im Mitschnitt bestimmt werden. Weder `8751` (Audinates FPGA-Controller-Metering) noch `8752` darf ohne Paketbeleg als DVS-Metering-Port angesetzt werden.

## 4. Optionale Dante-Domain-Manager- und Software-Ports

Diese Ports gelten nur, wenn die jeweilige Software/Funktion eingesetzt wird. DDM-Ports beschreiben Verbindungen zu bzw. auf dem DDM-Server; sie sind nicht mit den normalen Dante-Geräteports gleichzusetzen.

Anwendungen auf Basis der Dante Application Library (DAL) können weitere, anwendungsspezifische Ports für ARCP, DBCP, CMCP sowie Application Control & Monitoring verwenden. Audinate veröffentlicht dafür keine eine feste, für alle DAL-Anwendungen gültige Portliste; maßgeblich ist die Dokumentation der jeweiligen Anwendung.

| Funktion | Protokoll / Port | Art | Hinweis |
|---|---|---|---|
| Dante-Geräte ↔ DDM | UDP `8000` | Unicast | Gerätekommunikation mit DDM. |
| Controller ↔ DDM | TCP `8001` | Unicast | Controller-Kommunikation mit DDM. |
| DDM-Controller-Login | TCP `8443` | Unicast | Controller-Anmeldung am DDM. |
| Dante Device Link / QUIC zum DDM | UDP `8029` | Unicast | DDM Device Link laut Audinate-Porttabelle. |
| DDM Weboberfläche | TCP `80`, `443` | Unicast | HTTP bzw. HTTPS; HTTPS ist für den normalen sicheren Betrieb relevant. |
| DDM Enrollment via IP | UDP `8702` sowie UDP `8700`, `8800`, `28700`, `28800`, `38700`, `38800` | Unicast | Laut Audinate für Geräteaufnahme per IP; tatsächlicher Bedarf hängt von DDM-/Geräteversion und Enrollment-Weg ab. |
| Dante Via – extern | UDP `28700–28708`, `28800` | Unicast | Via Control & Monitoring. |
| Dante Via – intern | UDP `8850`, `24445`, `28900` | Unicast | Interne Via-Kommunikation. |
| Dante Virtual Soundcard – extern | UDP `38700–38708`, `38800` | Unicast | DVS Control & Monitoring. |
| DVS – intern | UDP `8850`, `8899`, `38900` | Unicast | Interne DVS-Kommunikation. |
| Dante Controller interne UI/Device-Kommunikation | TCP `8028`; UDP `8029` | Unicast | Controller-interne GraphQL-UI bzw. AO Device Communication; nicht als genereller Dante-Geräteport behandeln. |
| Dante Studio – Controller/Video-Websocket | UDP `48700`, `48800`, `48900`; TCP `4778` | Unicast | Dante Studio/Virtual Webcam; Produktfunktion abhängig. |

## 5. Benachbarte Medien- und AES67-Ports (nicht Steuerung/Metering)

Diese Flows können im selben Mitschnitt auftauchen, sind aber Audio-/Video-Transport oder AES67-Discovery und keine Metering-Ports.

| Funktion | Protokoll / Port | Ziel | Art |
|---|---|---|---|
| Dante Unicast Audio/Video | UDP `14336–15359` | Geräte-IP | Unicast |
| Dante Multicast Audio/Video | UDP `4321` | `239.255.0.0/16` | Multicast |
| AES67 RTP Audio | UDP `5004` (Standardangabe; konfigurierbar) | üblicherweise `239.69.0.0/16` | Multicast |
| AES67 SAP-Discovery | UDP `9875` | `239.255.255.255` | Multicast |

## 6. Praktische Zuordnung für Paketmitschnitte

| Beobachtete Destination | Wahrscheinliche Einordnung |
|---|---|
| `224.0.0.251:5353/UDP` | mDNS/DNS-SD Discovery |
| `224.0.1.129–132:319/320/UDP` | PTP Clocking |
| `224.0.0.231:8702/UDP` | Fork: Control-/Info-Meldungen |
| `224.0.0.233:8708/UDP` | Fork: Heartbeat/passive Signalpräsenz |
| `Empfänger-IP:8752/UDP` | Fork: detaillierter Meterstream, vom virtuellen Sender als Unicast gesendet |
| `224.0.0.231:8752/UDP` | Multicast auf Fork-Empfängerport; möglich, aber für reale Geräte nur dann belegt, wenn genau diese Ziel-IP im Mitschnitt steht |
| `Geräte-IP:8800/UDP` | häufig CMC Control/Monitoring; den angekündigten Port prüfen |
| `Controller-IP:8751/UDP` | Audinate Controller-Metering, besonders FPGA-basierte Geräte; Unicast |
| `Geräte-IP:4440/4444/4455/UDP` | Audio Control / ARC, Unicast |

Bei der Fehlersuche immer Quell-IP, Quellport, Ziel-IP, Zielport und Interface notieren. Ein Mitschnitt mit UDP `8751` allein beweist nicht, dass es sich um Multicast handelt; dafür muss die Ziel-IP eine Multicast-Adresse sein. Entsprechend kann UDP `8700` je nach Ziel-IP ein Unicast-Settings-Paket oder Teil des von Audinate aufgeführten Multicast-Bereichs sein.

## Quellen

### Audinate

- [Which network ports does Dante use? – aktuelle Audinate-Porttabelle](https://support.getdante.com/hc/en-gb/articles/5508285534239-Which-network-ports-does-Dante-use)
- [What do network administrators need to know about Dante? – Discovery, PTP, Multicast, Metering und Basisports](https://support.getdante.com/hc/en-gb/articles/6530356477599-What-do-network-administrators-need-to-know-about-Dante)
- [Dante Information for Network Administrators (PDF) – Control and Monitoring Traffic](https://audinateweb.sfo2.cdn.digitaloceanspaces.com/wp-content/uploads/2022/03/dante-information-for-network-admins.pdf)
- [DDM Info for Network Administrators (PDF)](https://audinateweb.sfo2.cdn.digitaloceanspaces.com/wp-content/uploads/2020/01/DDM_Info_for_Network_Administrators_v1.7.pdf)

### Lokaler Fork `Dante-network-audio-control`

- `packages/netaudio-core/src/protocol.rs` – Protokoll- und Portkonstanten, ARC-/CMC-Service-Namen und Multicast-Gruppen.
- `packages/netaudio-daemon/src/runtime.rs` – Empfangsgruppen und UDP-Ports für Control/Info und Heartbeat; Standardport des Metering-Listeners.
- `packages/netaudio-daemon/src/monitoring/settings.rs` – Multicast-Listener und konfigurierbarer Metering-Port.
- `packages/netaudio-daemon/src/devices/registry/metering.rs` – CMC Metering Start/Stop mit lokaler Empfänger-IP und Port.
- `packages/netaudio-daemon/src/monitoring/metering.rs` – Auswertung passiver Signalpräsenz und detaillierter Pegelframes.
- `packages/netaudio/src/netaudio/capture/fact.py` – generierte Protokollübersicht; enthält aktuell die oben markierte widersprüchliche UDP/8751-Zeile.
