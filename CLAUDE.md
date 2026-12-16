# CLAUDE.md – Tattoo Shop Simulator

Diese Datei gibt Claude (und anderen Mitwirkenden) den Kontext für dieses Repo.
Platzhalter sind mit `TODO:` markiert und werden ergänzt, sobald die Infos feststehen.

## Projekt-Kurzinfo

- **Spiel:** Tattoo Shop Simulator – Simulationsspiel, in dem man ein eigenes Tattoo-Studio aufbaut und führt.
- **Kernidee:** `TODO:` Kern-Gameplay-Loop beschreiben (z. B. Kunden empfangen, Motive entwerfen, tätowieren, Studio erweitern).
- **Engine:** Unreal Engine 5.9 (installiert unter `G:\EpicGames\UE_5.9`), Blueprint-Projekt.
- **3D-Assets:** Blender 5.3.1 (installiert unter `G:\Blender`).
- **Zielplattform:** Windows, Vertrieb über Steam (`TODO:` Steam-App-ID, sobald vorhanden).
- **Entwicklungsrechner:** Windows-PC.

## Sprache

- Kommunikation mit Shelly: **Deutsch**.
- Code, Bezeichner, Asset-Namen und Commit-Nachrichten: **Englisch**.
- Kommentare im Code: Englisch (kurz und nur wo nötig).
- Spieltexte: über Unreal-Lokalisierung (String Tables), nie hart im Code oder in Blueprints.

## Ordnerstruktur

Das Unreal-Projekt liegt in der Repo-Wurzel. Die Content-Unterordner werden angelegt, sobald dort Assets entstehen.

```
/                         Repo-Wurzel = Unreal-Projektordner
├── TattooShopSimulator.uproject
├── Config/               Unreal-Konfiguration (.ini)
├── Source/               C++-Code (falls verwendet)
├── Content/              Unreal-Assets
│   ├── Blueprints/       BP_ Klassen, nach Feature gruppiert
│   ├── Characters/       Kunden, Mitarbeiter
│   ├── Environment/      Studio-Einrichtung, Props
│   ├── Materials/        M_, MI_
│   ├── Textures/         T_
│   ├── Meshes/           SM_, SK_
│   ├── UI/               WBP_ Widgets
│   ├── Audio/
│   └── Maps/             L_ Level
├── SourceArt/            Blender-Quelldateien (.blend) und Rohtexturen
├── Tools/                Pipeline-Skripte (Blender/, Unreal/)
└── Docs/                 Design-Dokumente, Notizen
```

Nicht ins Repo: `Binaries/`, `Intermediate/`, `Saved/`, `DerivedDataCache/`, `.vs/`, gepackte Builds.

## Benennung (Unreal-Assets)

| Präfix | Typ |
|---|---|
| `BP_` | Blueprint-Klasse |
| `WBP_` | Widget-Blueprint (UI) |
| `BPI_` | Blueprint-Interface |
| `E_` / `S_` | Enum / Struct |
| `DT_` / `DA_` | Data Table / Data Asset |
| `SM_` / `SK_` | Static Mesh / Skeletal Mesh |
| `M_` / `MI_` | Material / Material Instance |
| `T_` | Textur (Suffix: `_D` Albedo, `_N` Normal, `_ORM` Occlusion-Roughness-Metallic) |
| `A_` / `AM_` | Animation / Anim Montage |
| `ABP_` | Animation Blueprint |
| `L_` | Level/Map |
| `SFX_` / `MUS_` | Soundeffekt / Musik |

Asset-Namen in PascalCase, ohne Leerzeichen und Umlaute: `SM_TattooChair`, `BP_Customer`.

## Blueprints vs. C++

- `TODO:` festlegen. Vorschlag: Gameplay-Prototyping in **Blueprints**; Systeme, die viel rechnen oder viel wiederverwendet werden (Speichern, Wirtschaft, Kunden-KI), später in **C++**.
- Spieldaten (Motive, Preise, Kunden-Typen) in Data Tables / Data Assets statt in Blueprint-Logik.

## Build und Test

- **Öffnen:** `TattooShopSimulator.uproject` doppelklicken (bei C++ vorher „Generate Visual Studio project files“).
- **Headless-Check (ohne Editor-Fenster):**
  `G:\EpicGames\UE_5.9\Engine\Binaries\Win64\UnrealEditor-Cmd.exe TattooShopSimulator.uproject -run=pythonscript -script="<pfad/zum/skript.py> <args>" -unattended -nosplash -NullRHI -stdout`
  Pfade im `-script`-Argument mit `/` schreiben, sonst gehen Backslashes verloren. Python-Plugin ist im Projekt aktiv; `unreal.log` erscheint mit `-stdout` nicht, für sichtbare Ausgaben `unreal.log_warning` nehmen.
- **Starten:** Im Editor „Play“ (PIE).
- **Packen:** Plattformen → Windows → Paket erstellen, Konfiguration *Shipping* für Releases.
- Claude läuft in der Cloud ohne Unreal. Builds, Tests und Editor-Aufgaben laufen auf Shellys PC (per Remote Control).

## Git-Regeln

- **Nie direkt auf `main` pushen.** Änderungen immer über Branch + Pull Request.
- Git auf Shellys PC kommt aus GitHub Desktop und ist nicht im PATH: `%LOCALAPPDATA%\GitHubDesktop\app-<version>\resources\app\git\cmd\git.exe` (Git LFS ist dabei).
- **Git LFS** für große Binärdateien (Regeln in `.gitattributes`): `.uasset`, `.umap`, `.fbx`, `.blend`, `.png`, `.tga`, `.psd`, `.wav`, `.mp3`. Keine dieser Dateien ohne LFS committen.
- Binärdateien (`.uasset`, `.umap`) lassen sich nicht mergen: vor dem Bearbeiten absprechen bzw. LFS-Locking nutzen.
- Keine generierten Ordner committen (siehe oben).
- Commit-Nachrichten kurz, englisch, im Imperativ: `Add tattoo chair mesh`.

## Blender-Pipeline

- **Exportformat:** FBX.
- **Maßstab:** 1 Blender-Einheit = 1 m; Unreal rechnet in cm. Szene auf Metric, Unit Scale 1.0; beim Import in Unreal Scale 1.0 prüfen.
- **Achsen:** Forward `-Y`, Up `Z` (FBX-Export: „Apply Transform“ an, Modifiers anwenden).
- **Ursprung:** Pivot am Boden in der Mitte des Objekts; Transforms vor dem Export anwenden (Strg+A).
- **Kollision:** einfache Kollision als `UCX_<MeshName>` mitexportieren.
- **Ablage:** `.blend` in `SourceArt/<Kategorie>/`, Import nach `Content/<Kategorie>/`.
- **Skripte (headless, getestet):**
  - Export: `G:\Blender\blender.exe -b <datei.blend> --python Tools/Blender/export_fbx.py -- <ausgabe.fbx>`
  - Import: `UnrealEditor-Cmd.exe TattooShopSimulator.uproject -run=pythonscript -script="Tools/Unreal/import_fbx.py <datei.fbx> /Game/Meshes"`
  - Test: Würfel 1 × 1 × 2 m in Blender ergibt in Unreal 100 × 100 × 200 cm, Pivot am Boden.
- `TODO:` Polygon-Budget und Texturauflösung festlegen.

## Hinweise für Claude

- Bei unklaren Design-Entscheidungen nachfragen statt raten.
- Unreal-Binärdateien (`.uasset`, `.umap`) nicht direkt bearbeiten; stattdessen beschreiben, was im Editor zu tun ist, oder per Remote Control auf Shellys PC arbeiten.
- Diese Datei aktuell halten, wenn sich Struktur oder Regeln ändern.
