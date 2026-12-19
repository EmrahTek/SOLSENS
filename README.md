# SOLSENS 4.0.0

SOLSENS wertet die Messungen von 17 PV-Zellen aus. Die Übersicht zeigt, welche feste Ausrichtung im gewählten Zeitraum die meiste Strahlungsenergie pro Quadratmeter erhielt. Sie stellt die beste gemessene Fläche der besten Schätzung auf einem 5°-Raster gegenüber.

## Projekt herunterladen

1. Öffnen Sie das Projekt auf GitHub und wählen Sie den Branch `main`.
2. Klicken Sie auf **Code → Download ZIP** und entpacken Sie das Archiv vollständig.
3. Öffnen Sie den Ordner, in dem `start.py`, `requirements.txt` und der Unterordner `src` liegen. Führen Sie die folgenden Befehle in diesem Ordner aus.

Sie benötigen Python 3.12 und eine grafische Desktop-Umgebung. Der erste Befehl erstellt eine virtuelle Umgebung im Ordner `.venv`. Der zweite lädt die benötigten Bibliotheken und erfordert normalerweise Internetzugang. **Für spätere Starts genügt der letzte Befehl** im selben Ordner. Die Standortsuche und die Auswertung laufen lokal.

### Windows mit PowerShell

Öffnen Sie PowerShell im Ordner, in dem `start.py` und `requirements.txt`
liegen. Falls nach dem Entpacken zwei Ordner namens `SOLSENS-main`
ineinander liegen, öffnen Sie den inneren Ordner.

Prüfen Sie, ob die benötigten Dateien vorhanden sind.

```powershell
Test-Path .\start.py
Test-Path .\requirements.txt
Test-Path .\src\solsens\resources\AMTOVZ_CSV_WGS84.csv
```

Alle drei Befehle sollen `True` ausgeben. Prüfen Sie bei `False` zuerst den
Ordner. Fehlt eine Datei im Projektordner, laden Sie den aktuellen Branch
`main` erneut als ZIP herunter und entpacken Sie ihn vollständig.

Prüfen Sie die Python-Version.

```powershell
py -3.12 --version
```

Wenn `Python 3.12.x` angezeigt wird, fahren Sie mit der virtuellen Umgebung
fort. Falls Python 3.12 fehlt, installieren Sie es mit diesem Befehl.

```powershell
winget install --id Python.Python.3.12 --exact --source winget
```

Falls `winget` nicht verfügbar ist, verwenden Sie den offiziellen
[Windows-Download von Python](https://www.python.org/downloads/windows/).
Öffnen Sie nach der Installation ein neues PowerShell-Fenster im
Projektordner und wiederholen Sie die Versionsprüfung.

Erstellen Sie beim ersten Start die virtuelle Umgebung und installieren Sie
die Abhängigkeiten. Für diesen Schritt brauchen Sie normalerweise
Internetzugang. Führen Sie den zweiten Befehl aus, sobald der erste
erfolgreich abgeschlossen ist.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r .\requirements.txt
```

Starten Sie SOLSENS aus demselben Projektordner. Für spätere Starts genügt
dieser Befehl.

```powershell
.\.venv\Scripts\python.exe .\start.py
```

### Linux und macOS

Öffnen Sie ein Terminal im Projektordner. Unter Linux müssen das Modul `venv` und die für Qt benötigten Systembibliotheken verfügbar sein.

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python start.py
```

Die Befehle setzen voraus, dass die Abhängigkeiten für Ihr Betriebssystem und Ihre Prozessorarchitektur verfügbar sind. Die Prüfung dieser Ausgabe erfolgte unter Debian 13 auf x86-64 mit Python 3.12 und Qt im Offscreen-Modus. Die Prüfung unter Windows, macOS und Ubuntu steht aus.

## Bedienung

### Eine Messung auswerten

1. Öffnen Sie **SOLSENS** und klicken Sie auf **CSV auswählen …**. Wählen Sie eine oder mehrere zusammengehörende Originaldateien derselben Messung aus.
2. Geben Sie unter **Standort** die Postleitzahl, den Ort oder die Gemeinde ein. Prüfen Sie Ort und Kanton in der Liste von swisstopo. Die Berechnung verwendet die Ortskoordinaten des Verzeichnisses.
3. Lassen Sie **Auffällig schwache oder konstante Kanäle ausschliessen** für die erste Auswertung aktiviert. Klicken Sie auf **CSV importieren und auswerten**. Die Übersicht öffnet sich nach der Berechnung.
4. Wählen Sie **Gesamte Messung** oder ein Startdatum und 1, 3 oder 7 Tage. Bei längeren Aufzeichnungen zeigt SOLSENS zunächst die ersten sieben Kalendertage. SOLSENS liest die Originaldateien und wertet eine Arbeitskopie aus.

**Wichtig für die Dateiauswahl**  
Die Spalten `ch00` bis `ch16` müssen ADC-Differenzwerte **vor** der Kanalkalibrierung enthalten. SOLSENS berechnet zuerst die nominale Bestrahlungsstärke, multipliziert sie genau einmal mit dem jeweiligen Kanalfaktor und korrigiert anschliessend den Temperatureinfluss. Eine bereits im Gerät angewandte Kanalkalibrierung würde dadurch doppelt berücksichtigt.

### Ergebnisse richtig lesen

| Feld in der Übersicht | Bedeutung |
|---|---|
| Messzeitraum | Erster und letzter verwendbarer Zeitstempel der Auswahl in Zürcher Ortszeit. Die Dauer ist der zeitliche Abstand, auf volle Minuten abgerundet. Sie kann Lücken enthalten. |
| Beste gemessene Ausrichtung | Die feste Sensorfläche mit der höchsten kumulativen Bestrahlung unter den vergleichbaren Messflächen. Die Messwerte sind kalibriert und temperaturkorrigiert. |
| Beste geschätzte Ausrichtung | Die feste Ausrichtung mit der höchsten berechneten Bestrahlung auf dem 5°-Raster. Das Hybridmodell kann auch Winkel zwischen den Sensoren schätzen. |
| Bestrahlung in kWh/m² | Über die gültigen Zeitintervalle summierte Strahlungsenergie pro Quadratmeter. Dieser Wert entscheidet über die Rangfolge. |
| Spitzenwert dieser Ausrichtung in W/m² | Höchste Bestrahlungsstärke derselben Fläche an einem 10-Sekunden-Messpunkt der Auswertung. Eine andere Fläche kann kurzzeitig einen höheren Wert erreicht haben. |

Der **Azimut** beginnt im Norden bei 0° und verläuft im Uhrzeigersinn über Ost (90°), Süd (180°) und West (270°). Die **Neigung** beträgt bei einer horizontalen Fläche 0° und bei einer senkrechten Fläche 90°. Eine horizontale Fläche hat keinen eindeutigen Azimut.

**Vergleich über gemeinsame gültige Zeitintervalle** gibt die tatsächlich verglichene Dauer in Dezimalstunden an. Der Vergleich umfasst nur Intervalle mit gültigen Werten der beteiligten Sensoren und des Modells. Die Dauer kann wesentlich kürzer sein als der Messzeitraum. Fehlt eine vergleichbare Schätzung, zeigt SOLSENS soweit möglich das Messergebnis mit seiner eigenen gültigen Dauer und den Hinweis «Kein direkter Vergleich möglich».

Die Rangfolge gilt für Wetter, Standort und Zeitraum dieser Messung. Aus der Bestrahlung allein lassen sich weder der Jahresertrag noch die elektrische Energie einer konkreten PV-Anlage ableiten. Kleine Unterschiede zwischen benachbarten Winkeln sollten zusammen mit der Messunsicherheit beurteilt werden. Das 5°-Raster beschreibt den Abstand der Rechenpunkte, keine garantierte Winkelgenauigkeit.

### Grafiken und Datenqualität

- Klicken Sie in der **Übersicht** auf die Kuppel oder die Richtungskarte, um die Ausrichtung in 5°-Schritten zu wählen. Durch Ziehen drehen Sie die Kuppel. Kreise zeigen die Sensoren. Der Zeitverlauf folgt der Auswahl. Bei fehlender Schätzung können die Sektoren die verfügbaren Messwerte anzeigen.
- **Momentan** zeigt die Bestrahlungsstärke, **Kumuliert** die Bestrahlung bis zum Zeitcursor. Wählen Sie 10 s, 1 min oder 5 min für die Anzeige. Die linke Ergebnisspalte bezieht sich auf den gesamten ausgewählten Zeitraum. SOLSENS berechnet sie bei einem Wechsel der Messung oder des Zeitraums neu.
- **Datenabdeckung** unten gibt den Anteil der verwendbaren Zeitstempel am erwarteten 10-Sekunden-Raster innerhalb der Aufzeichnung und der Auswahl an. Nachtwerte zählen mit. Auch bei 100 % kann ein einzelner Sensor auffällig sein. Unter **Erweitert → Datenqualität** finden Sie die Kanalprüfung. Die Marke bei 20 W/m² dient in der Grafik als Orientierung.
- **Erweitert → System → Dunkelsignal** zeigt positive und negative Signalwerte des ausgewählten Sensors als Bestrahlungsstärke-Äquivalent. Dafür werden vor der Mittelung nur Messpunkte mit einer Sonnenhöhe unter −18° ausgewählt. Kleine negative Werte beschreiben das Sensorsignal um den Nullpunkt.
- **Erweitert → System → Bewegung** zeigt die ersten fünf Minuten der Aufzeichnung und die Beschleunigung im gewählten Zeitraum. Die Geräteachsen X, Y und Z entsprechen den Feldern der CSV. Eine feste Zuordnung zu Himmelsrichtungen ist nicht dokumentiert. 1’000 mg entsprechen ungefähr der Erdbeschleunigung.

## Messdaten und Berechnung

### CSV-Format

UTF-8, Komma als Feldtrenner, eindeutige Spaltennamen in der ersten Zeile, ein Messzyklus alle 10 s. Zahlenfelder enthalten ganze Zahlen mit optionalem Vorzeichen. Leere Felder gelten als fehlend. Die Reihenfolge der Spalten ist frei. Die Schreibweise der Spaltennamen muss stimmen.

| Felder | Inhalt |
|---|---|
| `time_utc` | Pflichtfeld in UTC, beispielsweise `2026-11-28T21:19:06Z`. Die Anzeige verwendet `Europe/Zurich` mit Sommer- und Winterzeit. |
| `ch00` bis `ch16` | 17 Pflichtfelder mit ADC-Differenzen von −65’535 bis 65’535. Der Nullwert ist bereits berücksichtigt. |
| `z00` bis `z16` | 17 Pflichtfelder mit den zugehörigen Nullmessungen von −32’768 bis 32’767. Sie werden separat geprüft und kein zweites Mal abgezogen. |
| `t_zenit_cC`, `t_s45_cC`, `t_n90_cC`, `t_s90_cC` | Zelltemperaturen in Hundertstel Grad Celsius für ch00, ch05, ch09 und ch13. Für die vollständige Temperaturkorrektur sind gültige NTC-Daten erforderlich. |
| `acc_x_mg`, `acc_y_mg`, `acc_z_mg` | Drei Beschleunigungskomponenten in mg für die Bewegungsansicht. |
| `v_akku_mv`, `lade_stat` | Akkuspannung in mV und Ladezustand. 0 bedeutet «Lädt», 1 bedeutet «Aus». |
| `t_frei_cC`, `t_acc_cC`, `t_mcu_cC`, `i2c_fehler`, `verloren` | Weitere mögliche Gerätefelder. |

Der Import prüft die Spalten, sortiert chronologisch und entfernt identische Wiederholungen in der Arbeitskopie. Bei widersprüchlichen Zeilen zum gleichen Zeitpunkt bleibt der Zeitpunkt unbesetzt. Ungültige Zeitstempel und Messungen ausserhalb des Rasters werden getrennt erfasst. Der erste gültige Zeitstempel bestimmt die Phase des 10-Sekunden-Rasters.

### Kanalzuordnung und Faktoren

Die Faktoren stammen vom SOLSENS-Projektteam. Eine Protokollnummer und ein Kalibrierdatum lagen bei dieser Übergabe nicht vor. Prüfen Sie vor dem Feldeinsatz die Zuordnung zum verwendeten Gerät und zu den verbauten Zellen.

| CSV-Spalte | Ausrichtung | Azimut | Neigung | Faktor |
|---|---|---:|---:|---:|
| ch00 | Zenit | – | 0° | 1.0067 |
| ch01 | N45 | 0° | 45° | 0.9990 |
| ch02 | NO45 | 45° | 45° | 1.0310 |
| ch03 | O45 | 90° | 45° | 0.9882 |
| ch04 | SO45 | 135° | 45° | 0.9843 |
| ch05 | S45 | 180° | 45° | 0.9914 |
| ch06 | SW45 | 225° | 45° | 0.9928 |
| ch07 | W45 | 270° | 45° | 0.9898 |
| ch08 | NW45 | 315° | 45° | 1.0097 |
| ch09 | N90 | 0° | 90° | 0.9791 |
| ch10 | NO90 | 45° | 90° | 1.0168 |
| ch11 | O90 | 90° | 90° | 1.0077 |
| ch12 | SO90 | 135° | 90° | 1.0198 |
| ch13 | S90 | 180° | 90° | 1.0112 |
| ch14 | SW90 | 225° | 90° | 0.9693 |
| ch15 | W90 | 270° | 90° | 0.9915 |
| ch16 | NW90 | 315° | 90° | 1.0162 |

### Von der ADC-Differenz zur Bestrahlungsstärke

[irradiance.py](src/solsens/processing/irradiance.py) ordnet die Faktoren über die Spaltennamen zu. Die drei Rechenschritte liefern `nominal`, `calibrated` und `corrected`.

```text
E_nom         = ch × 15.625 × 10⁻⁶ V / 10 Ω / 0.0252 A × 1000 W/m²
              ≈ ch × 0.0620 W/m²
E_calibrated  = E_nom × Kanalfaktor
GAMMA         = (11.4 × 10⁻⁶ A/K) / 0.0252 A
E_corrected   = E_calibrated / (1 + GAMMA × (T_Zelle − 25 °C))
```

Der Code verwendet die vollständigen elektrischen Konstanten. Bei 25 °C ist der Temperaturfaktor genau 1. Das thermische Modell bildet über 10 Minuten einen gleitenden Mittelwert aus 60 kalibrierten Werten. Nur für diese Wärmeberechnung werden negative Eingangswerte auf null begrenzt. Die vier NTC-Positionen behalten ihre gemessene Temperatur. Für die übrigen Zellen wird die Temperatur über den angepassten Erwärmungskoeffizienten geschätzt. Ohne genügend Referenzwerte, bei ungültigem Temperaturfaktor oder bei gesperrtem Kanal entstehen Lücken.

`change_pct` beschreibt die **gemeinsame Wirkung von Kalibrierung und Temperaturkorrektur** gegenüber dem Nominalwert. Die Berechnung erfolgt ab 20 W/m² nominaler Bestrahlungsstärke. Die vorzeichenbehaftete Reihe `corrected` speist die Messwertauswertung, das Dunkelsignal und das Hybridmodell.

### Ausrichtung und Zeitintegration

Das [Hybridmodell](src/solsens/modelling/model.py) kombiniert eine isotrope Einstrahlung auf die geneigte Fläche mit einer Fourier-Anpassung zweiter Ordnung für die verbleibenden Abweichungen. Die angenommene Bodenreflexion beträgt 0.20. Die Werte zwischen den Neigungen werden mit Sinus- und Kosinustermen interpoliert. Das Modell benötigt eine Sonnenhöhe von mindestens 5°, eine gültige horizontale Referenz und je mindestens sechs gültige Sensoren mit ausreichendem Rang auf den beiden Ringen.

Der [Vergleich](src/solsens/modelling/comparison.py) verwendet für jede feste Fläche aufeinanderfolgende gültige 10-Sekunden-Messpunkte. Für jedes Paar gilt die Trapezregel

```text
H_Paar [kWh/m²] = (E₁ + E₂) / 2 × 10 / 3600 / 1000
```

Lücken werden nicht überbrückt. Einzelne Messpunkte ohne gültigen Nachbarn liefern keinen Beitrag. Für die direkte Rangfolge verwenden alle beteiligten Sensoren und alle Rasterflächen dieselben gültigen Paare. Der Spitzenwert stammt von deren Endpunkten. Die Messung und die Schätzung werden getrennt nach ihrer Summe geordnet. Ein ausgefallener Sensor wird nicht durch einen Messwert aus dem Modell ersetzt.

## Tests ausführen

Führen Sie nach der Installation der Abhängigkeiten im Projektordner den Befehl für Ihr System aus.

**Windows PowerShell**

```powershell
.\.venv\Scripts\python.exe run_tests.py
```

**Linux und macOS**

```bash
.venv/bin/python run_tests.py
```

Die Tests erzeugen temporäre Messdateien und zeichnen die Oberfläche im Hintergrund. Sie prüfen unter anderem die Kanalkalibrierung, die Temperaturkorrektur, den Umgang mit Messlücken, die Rangfolge der Ausrichtungen und die Bedienung der Grafiken. Nach einem erfolgreichen Durchlauf erscheint `OK`.

## Projektaufbau

`start.py` und `run_tests.py` finden das Paket über den Pfad zum Ordner `src`. Die Versionsvorgaben für die Laufzeitbibliotheken stehen in [requirements.txt](requirements.txt). [pyproject.toml](pyproject.toml) liest die Abhängigkeiten aus derselben Datei.

| Pfad | Aufgabe |
|---|---|
| `src/solsens/main.py` | Gemeinsamer Einstieg für die Oberfläche |
| `src/solsens/processing/` | CSV-Import, Qualität, Kanalzuordnung, Kalibrierung, Temperaturen, Sonnenstand und Zeitreihen |
| `src/solsens/modelling/` | Hybridmodell, Vergleich fester Flächen, Rekonstruktion und Validierung |
| `src/solsens/analysis.py`, `time_controller.py` | Messauswahl, Zeitraster und gemeinsamer Cursor |
| `src/solsens/plots/` | Matplotlib-Grafiken und Ergebnisspalte |
| `src/solsens/gui/` | PyQt6-Fenster, Importformular und Bedienung |
| `src/solsens/resources/` | Lokales Ortsverzeichnis und Herkunftsnachweis |
| `tests/` | Rechen- und Oberflächentests mit temporären Prüfdateien |

Die Anwendung speichert ihr Protokoll unter `logs/solsens.log` im jeweiligen Qt-Benutzerverzeichnis `AppLocalDataLocation`. Die mitgelieferte Datei `AMTOVZ_CSV_WGS84.csv` enthält das lokale Ortsverzeichnis. Bewahren Sie eigene Messdateien ausserhalb des Projektordners auf.

## Quellen und Dokumentation

### Daten und Berechnungen

- [Bundesamt für Landestopografie swisstopo, Amtliches Ortschaftenverzeichnis](https://www.swisstopo.admin.ch/de/amtliches-ortschaftenverzeichnis) liefert die WGS84-Ortskoordinaten für die Standortsuche. Die Datei `AMTOVZ_CSV_WGS84.csv` wurde unverändert aus V3 übernommen. Ihr Bezugsdatum ist unbekannt. Die [Nutzungsbedingungen für kostenlose Geodaten](https://www.swisstopo.admin.ch/de/nutzungsbedingungen-kostenlose-geodaten-und-geodienste) erlauben Bearbeitung und Weitergabe auch für kommerzielle Zwecke mit Quellenangabe. Quelle ist das Bundesamt für Landestopografie swisstopo. Der [Herkunftsnachweis](src/solsens/resources/QUELLE.txt) enthält die Prüfsumme der Datei.
- I. Reda und A. Andreas (2004), [Solar Position Algorithm for Solar Radiation Applications](https://www.sciencedirect.com/science/article/abs/pii/S0038092X0300450X), *Solar Energy* 76(5), 577–589, [DOI 10.1016/j.solener.2003.12.003](https://doi.org/10.1016/j.solener.2003.12.003). Grundlage der Sonnenstandsberechnung. Der [bibliografische Eintrag](https://research-hub.nrel.gov/en/publications/solar-position-algorithm-for-solar-radiation-applications-2/) belegt die Publikationsdaten. Die Güte des SOLSENS-Hybridmodells ist separat zu prüfen.
- [pvlib, Sonnenstand nach SPA](https://pvlib-python.readthedocs.io/en/stable/reference/generated/pvlib.solarposition.spa_python.html) erläutert Sonnenhöhe, Azimut und Zenitwinkel für den Standort und die Messzeit.
- [pvlib, Einfallswinkel](https://pvlib-python.readthedocs.io/en/stable/reference/generated/pvlib.irradiance.aoi.html) beschreibt den Winkel zwischen Sonneneinstrahlung und Flächennormale der Sensoren.
- [pvlib, AOI-Projektion](https://mikofski-pvlib-python.readthedocs.io/en/latest/reference/generated/pvlib.irradiance.aoi_projection.html) erläutert die Projektion des Direktanteils auf eine geneigte Fläche.
- [pvlib, Gesamteinstrahlung auf geneigte Flächen](https://pvlib-python.readthedocs.io/en/stable/reference/generated/pvlib.irradiance.get_total_irradiance.html) dient als Referenz für Direkt-, Himmels- und Bodenanteil. SOLSENS berechnet die isotropen Faktoren im eigenen Modell.
- [Lehrvideo zur Sonnendeklination](https://www.youtube.com/watch?v=GcA3tR_EWY0) wurde vom Projektteam als Anschauungsmaterial angegeben. Titel und Urheberschaft konnten nicht verifiziert werden. Die Zahlenberechnung verwendet pvlib.

### Darstellung und Statistik

- [Studyflix, Deskriptive Statistik](https://studyflix.de/statistik/deskriptive-statistik-1052) gibt einen Überblick über statistische Kennwerte zur Beschreibung von Messreihen.
- [Matplotlib-Galerie](https://matplotlib.org/stable/gallery/index.html) enthält Beispiele für Zeitreihen, Polardiagramme und dreidimensionale Darstellungen.
- [Riverbank Computing, PyQt](https://www.riverbankcomputing.com/software/pyqt/) beschreibt die Lizenzoptionen für die verwendete Qt-Anbindung.
