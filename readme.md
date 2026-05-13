# Flappy Bird CV

A modular Flappy Bird game controlled by face tracking (MediaPipe + OpenCV), now structured as a reusable game package with scene management, persistent settings, and binary high-score storage.

## Features

- Main menu, options menu, gameplay scene, and game-over scene
- Head-tracking controls using nose landmark position
- BGM and SFX with global volume slider + mute toggle
- Camera or video capture source selection
- Device rescan and automatic fallback if a source is unavailable
- GPU presentation path using OpenGL with shader-based post-processing
- Automatic software fallback when OpenGL context/shaders are unavailable
- Enhanced visual FX: particle trails, wind streaks, score sparks, and glow layers
- Bullet-hell boss phase at score `20+` with sequenced danmaku bullet patterns
- Persistent high score in binary format (`flappycv/data/highscore.dat`)
- Persistent settings in binary format (`flappycv/data/settings.dat`)
- Optional face mesh overlay during gameplay

## Project Structure

```text
flappycv/
  assets.py          # Fonts + sprite loading
  audio.py           # BGM/SFX control
  capture.py         # Camera/video capture discovery + reading
  config.py          # Constants + settings dataclass
  entities.py        # Bird/pipe gameplay entities
  game.py            # Main app + scene switching
  opengl_renderer.py # OpenGL presenter + post-process shader
  particles.py       # Lightweight particle systems
  scene_base.py      # Base scene interface
  storage.py         # Binary persistence (settings + high score)
  tracker.py         # MediaPipe face tracking wrapper
  visuals.py         # Background/panel rendering helpers
  data/              # Runtime binary files
  scenes/
    main_menu.py
    options_menu.py
    gameplay.py
    game_over.py
  ui/
    controls.py      # Button, slider, toggle, selector
main.py              # Thin entrypoint
assets/
  sprites/
    character.png        # Boss sprite used for bullet-hell phase
    bullet/              # Bullet sprite sequence, e.g. bullet_1.png .. bullet_8.png
  audio/
  videos/            # Optional local video files for "Video Capture"
```

## Bullet-Hell Assets

- Boss trigger: when score reaches `20`, a boss enters from off-screen, hovers, then starts firing Touhou-style patterns.
- Boss sprite path: `assets/sprites/character.png`
- Bullet sprite folder: `assets/sprites/bullet/`
- Bullet sequence: files are loaded in numeric order from filename digits (`bullet_1`, `bullet_2`, ...), then cycled repeatedly for color variation.
- Bullet orientation: source bullet art is expected to face **up** (front at top); runtime rotates each bullet to movement direction.
- Boss battle music: `assets/audio/boss-battle.mp3` (fades in when boss phase starts, default BGM fades out).
- Boss now has health + 3 phases. Passing pipes during boss battle damages the boss.
- Boss pattern cycles are fixed and longer-duration, with expanded pattern variety (more than 4).
- After boss defeat, gameplay returns to regular Flappy Bird flow.
- Difficulty affects boss battle: `Easy`, `Normal`, `Hard`, `Lunatic` (set in **Options**).

## Setup

```bash
pip install -r requirements.txt
python main.py
```

## Controls

- Menu navigation: mouse
- Gameplay:
  - Move head up/down to move bird
  - `↑` / `↓` keyboard fallback movement
  - `P` to pause/unpause
  - `ESC` to return to main menu

## Video Capture Mode

If you want to use a video file instead of a webcam:

1. Put files (`.mp4`, `.avi`, `.mov`, `.mkv`, `.wmv`) inside `assets/videos/`.
2. Open **Options**.
3. Change **Capture Source** to **Video File**.
4. Select a file from **Video Capture**.

## Dependencies

- `pygame`
- `PyOpenGL`
- `opencv-python`
- `opencv-contrib-python`
- `mediapipe`

## License

MIT License. See [LICENSE](LICENSE).
