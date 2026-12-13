# MERIDIAN - A Grand Strategy Atlas (v2)

A real-time, pixel-art world-conquest strategy game in **Python 3.11+ / Pygame**. Start as a tiny tribe, settle land, build houses,
castles, ports and roads, raise armies that evolve from clubs to missiles, and conquer the world while a living nature (animals, weather,
seasons, day and night) and a newspaper report everything that happens. Plays in **English and Arabic**.

## 1. Install and run (Windows, step by step)
1. Install **Python 3.11 or newer** from <https://www.python.org/downloads/> (tick **Add python.exe to PATH**).
2. Unzip `Meridian.zip`, open the folder, click the address bar, type `powershell`, press Enter.
3. Create a virtual environment: `python -m venv .venv`
4. Activate it: `.venv\Scripts\Activate.ps1` (PowerShell; if blocked run `Set-ExecutionPolicy -Scope Process Bypass` first) or `.venv\Scripts\activate.bat` (Command Prompt)
5. Install: `pip install -r requirements.txt`
6. Run: `python main.py`

Next time: open a terminal in the folder, activate again, `python main.py`. Or just double-click **`run_windows.bat`**.
macOS/Linux: `python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt && python3 main.py`

## 2. How a game starts
**New Game** -> choose your nation name, your **tribe colour**, **Real World** (real countries, climates and coasts) or **New World**
(a freshly generated world per seed), click any territory (you get terrain, resources, potential, advantages and disadvantages) or pick a
random start -> **Found Settlement**. The game then begins with a **tutorial on a small island**. It is the default start, but a
**Skip tutorial** button is always visible; finishing or skipping launches your real game. (Untick *Play tutorial first* to skip it entirely.)

## 3. Controls
| Input | Action |
|---|---|
| **Right-click anything** | Details + every action available there: your land, enemy land, free land, an army, open sea |
| Left click | Select territory / army (click animals, birds, fish, clouds too: they react!) |
| Left drag / arrow keys | Pan |
| Wheel / `+` `-` | Zoom (crisp pixel steps) |
| `Space` | Pause / resume; `1` `2` `3` = 1x / 2x / 4x speed |
| `D` `T` `A` `E` `N` | Diplomacy, Technology, Armies, Empire, Newspaper |
| `Tab` | Cycle armies; `F5` quick-save; `Esc` menu / close |

The mouse reacts to everything: hover any territory, building, fleet, animal, chip in the top bar or button for a tooltip; the cursor
scares animals and birds, stirs fish, rain, snow and dust, and ripples the sea.

## 4. Gameplay
- **Real time.** The world runs live; pause and speed buttons are in the top bar. Claiming free land costs **no gold**; only a short settler cooldown limits you.
- **OpenFront-style attacking.** Select an enemy territory, pick **25 / 50 / 75 / 100 %** of your troops and attack. You can also order armies by hand.
- **Houses** (as many as you have plots), each upgradeable through **8 levels** with a different look in every era. Houses raise **troop capacity**.
- **Castles** train soldiers faster and add capacity. **Defensive lines** (palisade -> wall -> bastion -> trenches -> bunkers) are drawn along your borders.
- **Roads** link territories (and the houses, castles and ports inside them). More road levels = faster marches, better supply, richer trade, quicker recruiting.
- **Ports and ships.** Build a port, then station **guard ships** that patrol your coast, boost defence and protect trade; ports also enable sea routes.
- **Eras advance with time only** (Stone -> Bronze -> Iron -> Gunpowder -> Industrial -> Modern). Nothing else speeds them up. Weapons and look change every era
  (clubs, spears, phalanx, muskets, rifles, mechanised troops; tanks; catapults to cannons to bombers) and units get costlier and stronger.
- **Costly late-era weapons:** cannon barrage, dynamite, rocket strike (right-click an enemy territory at war). They cost gold and have cooldowns.
- **Money** comes from **trade** (markets, ports, ships, trade goods, agreements, road network) and **control** (taxes, rewards).
- **Rewards for total control:** hold every territory of a landmass or of a whole country and receive gold and a lasting income bonus.
- **Strategy depth is still there:** logistics (supplies starve far-off armies), terrain, morale, commanders, sieges, stability and rebellion, diplomacy, balance of power, AI personalities, technology (bonuses only), events.
- **Auto-governor:** *Military budget* and *Auto-develop* (Empire tab) automate recruiting and building so you can focus on the war.

## 5. War is shown, not hidden
Battles leave **blood**; the **fallen stay on the field** as bodies and are **buried slowly** (graves appear), while coastal lands push some out to sea.
Bigger armies leave more dead. Unburied dead cause disease and unrest. Carrion birds circle large battlefields. Sieges burn; strikes explode.

## 6. A living world
Wildlife by climate (deer, camels, elephants, bears, goats, horses...), flocks of birds, schools of fish, ships and clouds with shadows; wind that gusts and
changes direction; **seasons** (tinting, falling leaves, snow), **day and night**, and weather in periods: clear, cloudy, rain, **thunderstorms with lightning and thunder**,
snow in the cold. Every territory has its own biome identity: palette, mood, vegetation and wildlife.

## 7. The Meridian Chronicle
A newspaper (button in the top bar, key `N`, and a scrolling headline ticker) turns world events into headlines and articles, adds feature pieces and a live **Trends of the week**
panel (strongest army, richest treasury, largest empire, rising power, war watch, balance of power). Click a story to jump to it on the map.

## 8. Audio
All synthesised in code (no copyrighted audio): a calm **fingerpicked guitar** score over looping nature (waves, wind, birdsong, rustling trees), battle clashes, cannon fire and thunder.
Put your own `click.wav / notify.wav / battle.wav / cannon.wav / thunder.wav / turn.wav` in `assets/audio/` to override the effects.

## 9. Language (English / Arabic)
Main menu (top right) or Settings. Uses the bundled *Noto Sans Arabic* (SIL OFL) plus `arabic-reshaper` and `python-bidi`. Menus, panels, buttons, tutorial, eras, units, buildings,
diplomacy and newspaper headlines are translated; text without a translation falls back to English, and layouts are not mirrored right-to-left.

## 10. Save / load
`Esc -> Save Game` (3 slots), `F5` quick-save, autosave every 20 ticks, load from the main or pause menu. JSON files in `saves/`; the world is rebuilt from its seed/kind; corrupt files are detected.

## 11. Architecture (for readers and recruiters)
```
main.py                  entry point
game/config.py           all tuning: map, biomes, eras, economy, war
game/core/               app shell (real-time loop, state machine), state, models, setup, simulation, actions, victory
game/world/              procedural + real-world map generation, regions, territory, roads
game/economy/            food, taxes, trade, houses, troop capacity, development tiers, stability
game/military/           armies, eras and weapons, combat, sieges, logistics, aftermath (blood/corpses/graves)
game/diplomacy/          opinions with explainable modifiers, wars, alliances, balance of power
game/ai/                 FSM + utility AI (nations, armies, diplomacy)
game/press.py            the newspaper;  game/rewards.py  total-control rewards;  game/tutorial.py  tutorial island
game/ui/                 pixel theme, immediate-mode widgets, map art, map view, layers (settlements/roads/weather), sprites, ambient life, HUD, windows, menus, context menu
game/audio.py            Karplus-Strong guitar + nature synthesis;  game/i18n.py  English/Arabic
data/                    JSON: units, buildings, technologies, events, nations, baked world map
tools/bake_world.py      developer tool that bakes Natural Earth country polygons into data/maps/world.json
tests/                   50 unit tests
```
**Simulation order each tick:** AI -> movement -> settling -> battles -> sieges -> supply -> burial of the dead -> economy -> stability -> diplomacy -> balance of power -> events -> rewards -> victory -> newspaper.
**AI:** finite-state machine (GROW / PREPARE / WAR / RECOVER) with utility scoring shaped by personality; same rules as the player; builds houses, roads and fleets and uses late-era strikes.
**Pixel art** is drawn procedurally (soldiers of every era, horses, siege engines, ships, houses of 8 levels per era, castles, defences, animals) with automatic outline and shading.

## 12. Tests
`python -m unittest discover -s tests -v`

## 13. Windows executable
`build_windows.bat` or: `pip install pyinstaller` then
`pyinstaller --onefile --windowed --name Meridian --add-data "data;data" --add-data "assets;assets" main.py` -> `dist\Meridian.exe` (saves go beside the exe).

## 14. Credits and licences
Real-world borders: Natural Earth (public domain). Arabic font: Noto Sans Arabic (SIL Open Font License, `assets/fonts/OFL.txt`). Everything else is original code.

## 15. Known limitations (honest list)
- The pixel art is generated by code: detailed and consistent, but not hand-drawn by an artist.
- Arabic covers the interface and headlines, not every dynamic sentence; layouts are not mirrored right-to-left.
- The real-world map is a simplified 110 m dataset (~125 territories; tiny countries are merged or omitted; Antarctica is left out).
- No naval battles: ships act as coastal guards and trade protectors; armies cross the sea by port links.
- Balance comes from AI-vs-AI simulation and tests, not long human playtests; tune `game/config.py` and `data/*.json`.
- Late game gold can pile up; the costly strikes, upgrades and upkeep are the sinks.
