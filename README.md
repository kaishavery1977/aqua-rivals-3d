# 🌊 Aqua Rivals 3D

<p align="center">
  <a href="https://github.com/kaishavery1977">
    <img src="docs/social-preview.png" width="100%" alt="Aqua Rivals 3D — 3D aquarium race (Python + Panda3D). Click to view Kais Havery on GitHub.">
  </a>
</p>

<p align="center">
  <a href="https://github.com/kaishavery1977"><b>👤 View all my projects on GitHub (@kaishavery1977)</b></a>
  &nbsp;·&nbsp; <a href="https://github.com/kaishavery1977?tab=repositories">All repositories</a>
</p>

<p align="center"><b>A 3D competitive aquarium game for Windows PC — Python + Panda3D.</b><br>
Two players share one keyboard and one screen: each owns an aquarium, catches
wild fish, feeds them until they mature, and races through ten campaign levels.</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.12">
  <img src="https://img.shields.io/badge/Panda3D-1.10-8B5CF6?style=for-the-badge" alt="Panda3D">
  <img src="https://img.shields.io/badge/Platform-Windows%20desktop-blue?style=for-the-badge" alt="Windows">
  <img src="https://img.shields.io/badge/License-MIT-blue?style=for-the-badge" alt="MIT License">
</p>

> Visual upgrade (Phases 0–7) complete: baked UI kit, continuous deep-water
> tanks, merged two-geom fish — verified within a strict frame budget
> (16.6 ms avg / 20 ms p95) on integrated graphics.

## 🖼️ Screenshots

| Menu (live 3D showcase) | Gameplay |
| :---: | :---: |
| <img src="docs/images/menu.png" width="420" alt="Main menu with live 3D showcase"> | <img src="docs/images/07_gameplay.png" width="420" alt="Split-screen aquarium gameplay"> |

| Results | Levels & collection in the full set |
| :---: | :---: |
| <img src="docs/images/14_results.png" width="420" alt="Level results with winner glow"> | See `docs/images/` for menu, level select, collection, settings, controls, pause |

## 🚀 Quick start

```bash
python -m pip install -r requirements.txt
python main.py
```

Python **3.12** + Panda3D **1.10** (see `requirements.txt`). **F11** toggles
borderless fullscreen; **ESC** pauses; all keys remappable in Settings.

## 🎮 Gameplay

- Swim to a wild fish and press your action key (**F** / **L**) to catch it — it joins *your* tank with a halo in your colour.
- Feed your fish (3 feeds mature it) to raise value and happiness. No shop, no selling — every fish is one you caught.
- Mission objectives on the HUD (catch, grow, feed, earn, rares, happiness): finish first to win instantly, otherwise highest score at the timer wins.
- **10 campaign levels**, star ratings, remappable controls, shared JSON save.

| Player 1 (left) | Player 2 (right) |
|---|---|
| W/A/S/D move · F catch/feed · G inspect | Arrows move · L catch/feed · K inspect |

## ✨ Engineering highlights

- **Draw-call discipline** — fish are merged two-geom models (body + tail), scenery flattened into static batches; gates in `tools/` enforce the 16.6 ms budget (`_probe_perf.py --strict`).
- **Shared UI kit** — baked glass panels/buttons (`ui_theme.py` + `ui_art.py` cache), so restyling adds no geometry; 200 ms node-only screen transitions.
- **Performance-aware settings** — Effects Quality & Fish Detail (vertex LOD) apply live; MSAA cost measured and defaulted off for integrated GPUs.
- **Procedural everything** — 3D models/materials (`art3d.py`), generated audio (`audio.py`), animated intro with real loading progress.
- **Verification battery** — headless self-test (78 checks), smoke checks (30), layout gate (~385 widgets), FPS probes per quality preset.

## 🗂️ Source map

| File | Role |
|---|---|
| `main.py` | Entry point, DPI awareness, boot |
| `game.py` | State machine, split-screen cameras, input, level flow |
| `intro.py` | Animated wordmark + real loading + water wipe |
| `aquarium.py` | Tank geometry, wild-fish pool, decorations |
| `player.py` / `fish.py` | Crab controller & economy / fish models, growth, rarity |
| `ui.py` / `ui_theme.py` / `ui_art.py` | Widgets & HUD / design tokens / baked panel & icon artwork |
| `menus.py` | Menu, level select, collection, how-to, settings, keys, pause, results |
| `level_manager.py` / `mission_manager.py` / `score_manager.py` | Levels & stars / objectives / scoring |
| `save_manager.py` / `settings.py` | JSON persistence with corruption recovery / all tunables in one place |
| `art3d.py` / `audio.py` / `demo.py` | Procedural models / generated SFX & music / attract mode |

## 📱 Aqua3D 2.0 (Android line)

The `Aqua3d_2.0/` line in the author's workspace extends this game with a
mobile build pipeline (Android AAB/APK artifacts + Windows installer). It is
developed separately and not vendored into this curated repository — this
repo is the clean, runnable Panda3D desktop game.

## 📄 License

MIT — © 2026 Kais Havery (bundled fonts are under the SIL Open Font License).
