# Style Bible — Fleet Battle (`fleet_fable` v09)

> Status: Active Production Reference (Phase 2 motion & lookdev overhaul after user review of `v08`)
> Motion/Look Reference: Lesoa Design (`Blender 宇宙巡洋艦 大気圏降下 + 艦首魚雷発射`, heavy mass, smooth inertial tracking camera, weathered steel)
> Scope: `D:\ai_tmp\fleet_fable\` (all cuts `c12`, `c3`, `c45`, `c6`, `c7`, `c8`)
> Coordinate Convention: **meters, `+Z` world up, `+Y` ship bow, camera base looks along `+Y` world (`-Z` cam forward, `+X` cam right, `+Z` world = `+Y` cam up)**

## 1. Visual Intent & Anti-Goals
Heavy, grounded orbital fleet combat with **true 180° shutter motion blur**, **3D tracking camera parallax**, **inertial ship momentum & hit-recoil**, and **weathered military metallurgy** against deep obsidian space — never toy plastic!

Anti-goals (FORBIDDEN):
- Un-keyframed static renders with zero motion blur (causes 24fps strobing)
- Frozen `(0,0,0)` camera with stiff crab-walking / mirrored robotic ships
- Bright saturated LEGO yellow, electric royal blue, or screaming neon cyan trim strips
- Bright blue nebula wallpaper filling `c8`
- Uniform thick yellow stick beams + generic round glow balls
- High-pitch 1980s Atari *pew-pew* laser sweeps

## 2. Weathered Military Shader Pass (`build_cut.py`)
Applied non-destructively inside `link_asset()` over the approved v3.2 GN ships (`YELLOW.blend` / `BLUE.blend`):
- **Yellow Fleet (Weathered Ochre-Titanium)**: Hue/Sat `sat=0.42`, `val=0.54`, procedural grime multiplier (`Scale=0.14`, `0.60..1.08`), Metallic `0.68..0.88`, procedural Roughness `0.26..0.58`, micro-bump `Strength=0.14`.
- **Blue Fleet (Dark Naval Slate-Gunmetal)**: Hue/Sat `sat=0.36`, `val=0.44`, same grime/metallic/roughness/bump stack.
- **Emissives toned down**: `emission_strip` `4.2 -> 0.75/0.90`, `windows` `4.8 -> 2.0`, `nav_*` `8.5 -> 2.4`, `engine_hot` `6.8 -> 5.4`.

## 3. Motion & Camera Rig
- **Real Blender Keyframes**: every camera, planet, ship, and `fx_light` is keyframed across `-1..N` (`QUATERNION` rotation) and rendered via `sc.frame_set(f)`.
- **180° Shutter Motion Blur**: `use_motion_blur=True`, `motion_blur_shutter=0.5`, `motion_blur_position='CENTER'`, EEVEE `motion_blur_steps=4`, `overscan_size=4.0`.
- **3D Parallax & Weight**: `cam.pos` spline translates through 3D space on every CG cut; low-frequency inertial handheld breathing (`0.24–0.38°`); physical shockwave kicks on explosions/hits (`c45`, `c7`).
- **Inertial Ships**: automatic coordinated banking (`auto_bank_gain`), subtle low-freq heave/wobble, physical **recoil + shudder + slow listing roll** on `c7` impacts (`12.2s`, `12.6s`, `13.4s`), staggered non-mirrored entry in `c8` (`yL` enters earlier/higher, `yR` enters `~0.36s` later, closer/lower).

## 4. Sky, Lighting & Color Management
- **Hard Sun Key + Cool Rim** (`RIM.use_shadow=False`, `FXL.use_shadow=False`, `shadow_resolution_scale=1.0`, `shadow_ray_count=4`, `shadow_step_count=12`, `shadow_jitter_overblur=22.0`, `clip_start=2.0`).
- **`c8` Space**: deep void black with subtle distant smoky slate-cyan mist (`neb_gain=0.26`, `neb_pow=2.2`, crisp stars `star_gain=2.3`).
- **AgX + ASC CDL (`post.py`)**: raw scene-linear EXR intermediate -> **tapered plasma/energy bolts** with directional muzzle/impact flash spikes -> HDR explosion roll-off (`plate_lw=7.0`) + full-canvas crimson halo -> anamorphic glare -> AgX filmic curve -> CDL (`sat=0.94`, `offset=[0,0.001,0.004]`, `power=[1.06,1.05,1.03]`) -> subtle chromatic aberration (`0.0014`) + vignette (`0.30`) + film grain (`0.011`).

## 5. Audio Policy
- **Local review video (`final_v09.mp4`)**: heavy low-frequency cinematic mix (`scripts/audio.py`, `-14 LUFS / -1 dBTP` — deep orbital rumble bed, muffled cannon sub thuds, metallic hull impacts, rolling brown-noise explosion shockwaves, sub booms, subtle electrical arc crackle; ZERO *pew-pew* laser whistles).
- **Public OSS preview (`fleet_fable_final_v09_480p.mp4`)**: strictly **MUTED (`-an`, 0 audio streams)**.

## 6. Review Rule (Critical Lesson Learned)
- **ALWAYS watch the actual `.mp4` video** — never approve motion, shading, or audio from still thumbnails alone!
