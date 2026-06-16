from __future__ import annotations

from dataclasses import replace

import pygame

from .assets import AssetBank
from .audio import AudioManager
from .capture import CaptureSource, discover_camera_indices, discover_video_files, probe_video_size
from .config import (
    CAPTURE_CAMERA,
    CAPTURE_VIDEO,
    DIFFICULTY_LEVELS,
    FPS,
    VIDEOS_DIR,
    DEFAULT_WINDOW_SIZE,
    MIN_WINDOW_SIZE,
    MAX_WINDOW_SIZE,
    GameSettings,
)
from .scenes.game_over import GameOverScene
from .scenes.gameplay import GameplayScene
from .scenes.loading import LoadingScene
from .scenes.main_menu import MainMenuScene
from .scenes.options_menu import OptionsScene
from .opengl_renderer import OpenGLRenderer, OpenGLRendererError
from .storage import HighScoreStore, SettingsStore
from .tracker import FaceTracker


class FlappyCVApp:
    def __init__(self) -> None:
        pygame.init()
        pygame.display.set_caption("Flappy Bird CV")

        self.settings_store = SettingsStore()
        self.high_score_store = HighScoreStore()
        self.settings = self.settings_store.load()
        self.high_score = self.high_score_store.load()

        self.available_cameras: list[int] = []
        self.available_videos: list[str] = []
        self.refresh_capture_options(scan_cameras=False)

        self.capture_source = CaptureSource()
        detected_size = self._initial_window_size()
        self.window_size = self._sanitize_window_size(detected_size)

        self.opengl_renderer: OpenGLRenderer | None = None
        self.opengl_enabled = False
        self.opengl_init_error: str = ""
        self.screen = self._init_display(self.window_size)
        self.frame_surface = pygame.Surface(self.window_size).convert()
        self.clock = pygame.time.Clock()
        self.running = True
        self.current_fps = float(FPS)
        self.cheat_noclip = False

        self.assets = AssetBank(self.window_size)
        self.audio = AudioManager()
        self.audio.apply_settings(self.settings)
        self.face_tracker = FaceTracker()

        self._scene_instances = {
            "main_menu": MainMenuScene(self),
            "options": OptionsScene(self),
            "loading": LoadingScene(self),
            "gameplay": GameplayScene(self),
            "game_over": GameOverScene(self),
        }
        self.current_scene = None
        self.change_scene("main_menu")

    def run(self) -> None:
        while self.running:
            dt = self.clock.tick(FPS) / 1000.0
            dt = min(dt, 1.0 / 30.0)
            measured_fps = self.clock.get_fps()
            if measured_fps > 0.0:
                self.current_fps = self.current_fps * 0.9 + measured_fps * 0.1
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.request_quit()
                    break
                if self.current_scene is not None:
                    self.current_scene.handle_event(event)

            if not self.running:
                break
            self.audio.update()
            if self.current_scene is not None:
                self.current_scene.update(dt)
                self.current_scene.draw(self.frame_surface)
            self._draw_debug_overlay(self.frame_surface)
            self._present_frame(dt)

        self.shutdown()

    def change_scene(self, name: str, **kwargs) -> None:
        next_scene = self._scene_instances[name]
        if self.current_scene is not None:
            self.current_scene.on_exit()
        self.current_scene = next_scene
        self.current_scene.on_enter(**kwargs)

    def start_game(self) -> None:
        self.change_scene(
            "loading",
            task=self.ensure_capture_ready,
            target_scene="gameplay",
            return_scene="main_menu",
            message="Starting camera",
        )

    def finish_game(self, score: int) -> None:
        score = max(0, int(score))
        new_high_score = score > self.high_score
        if new_high_score:
            self.high_score = score
            self.high_score_store.save(self.high_score)
        self.change_scene("game_over", score=score, new_high_score=new_high_score)

    def request_quit(self) -> None:
        self.running = False

    def shutdown(self) -> None:
        self.capture_source.close()
        self.face_tracker.close()
        if self.opengl_renderer is not None:
            self.opengl_renderer.shutdown()
            self.opengl_renderer = None
        pygame.quit()

    def ensure_capture_ready(self) -> bool:
        return self.capture_source.configure(self.settings)

    def refresh_capture_options(self, scan_cameras: bool = False) -> None:
        discovered = discover_camera_indices() if scan_cameras else []
        if discovered:
            self.available_cameras = discovered
        else:
            preferred = max(0, int(self.settings.camera_index))
            self.available_cameras = [preferred] if preferred != 0 else [0]
            if 0 not in self.available_cameras:
                self.available_cameras.append(0)
        self.available_videos = discover_video_files(VIDEOS_DIR)
        self._sanitize_settings()

    def preview_audio(self, candidate: GameSettings) -> None:
        self.audio.apply_settings(candidate)

    def set_settings(self, settings: GameSettings, reconfigure_capture: bool = False) -> None:
        self.settings = replace(settings)
        self._sanitize_settings()
        self.audio.apply_settings(self.settings)
        if reconfigure_capture:
            self.capture_source.configure(self.settings)

    def save_settings(self) -> None:
        self.settings_store.save(self.settings)

    def _sanitize_settings(self) -> None:
        self.settings.master_volume = max(0.0, min(1.0, self.settings.master_volume))
        self.settings.camera_index = max(0, int(self.settings.camera_index))
        self.settings.show_fps_counter = bool(self.settings.show_fps_counter)
        self.settings.disable_boss_battle = bool(self.settings.disable_boss_battle)
        self.settings.debug_mode = bool(self.settings.debug_mode)
        if self.settings.difficulty not in DIFFICULTY_LEVELS:
            self.settings.difficulty = DIFFICULTY_LEVELS[1]

        if self.settings.camera_index not in self.available_cameras:
            self.settings.camera_index = self.available_cameras[0]

        if self.settings.capture_mode == CAPTURE_VIDEO:
            if not self.available_videos:
                self.settings.capture_mode = CAPTURE_CAMERA
                self.settings.video_path = ""
            elif self.settings.video_path not in self.available_videos:
                self.settings.video_path = self.available_videos[0]
        else:
            self.settings.capture_mode = CAPTURE_CAMERA

    def _initial_window_size(self) -> tuple[int, int]:
        if self.settings.capture_mode == CAPTURE_VIDEO and self.settings.video_path:
            video_size = probe_video_size(self.settings.video_path)
            if video_size is not None:
                return video_size
        return DEFAULT_WINDOW_SIZE

    def _draw_debug_overlay(self, surface: pygame.Surface) -> None:
        if not self.settings.show_fps_counter:
            return
        renderer_label = "OpenGL" if self.opengl_enabled else "Software"
        text = self.assets.fonts.small.render(f"FPS: {self.current_fps:.1f}", True, (232, 249, 255))
        mode = self.assets.fonts.small.render(f"Renderer: {renderer_label}", True, (167, 219, 255))
        rect = text.get_rect(topright=(self.window_size[0] - 18, 16))
        panel_width = max(rect.width, mode.get_width()) + 16
        panel_height = text.get_height() + mode.get_height() + 14
        panel = pygame.Surface((panel_width, panel_height), pygame.SRCALPHA)
        pygame.draw.rect(panel, (9, 24, 46, 176), panel.get_rect(), border_radius=8)
        pygame.draw.rect(panel, (128, 202, 255, 132), panel.get_rect(), 1, border_radius=8)
        panel_pos = (self.window_size[0] - panel_width - 10, 10)
        surface.blit(panel, panel_pos)
        surface.blit(text, (panel_pos[0] + 8, panel_pos[1] + 4))
        surface.blit(mode, (panel_pos[0] + 8, panel_pos[1] + text.get_height() + 6))

    @staticmethod
    def _sanitize_window_size(size: tuple[int, int]) -> tuple[int, int]:
        width, height = float(size[0]), float(size[1])
        if width <= 0 or height <= 0:
            return DEFAULT_WINDOW_SIZE

        min_width, min_height = MIN_WINDOW_SIZE
        max_width, max_height = MAX_WINDOW_SIZE

        scale_up = max(min_width / width, min_height / height, 1.0)
        width *= scale_up
        height *= scale_up

        scale_down = max(width / max_width, height / max_height, 1.0)
        width /= scale_down
        height /= scale_down

        return int(round(width)), int(round(height))

    def _init_display(self, window_size: tuple[int, int]) -> pygame.Surface:
        width, height = window_size
        pygame.display.gl_set_attribute(pygame.GL_DOUBLEBUFFER, 1)
        pygame.display.gl_set_attribute(pygame.GL_MULTISAMPLEBUFFERS, 1)
        pygame.display.gl_set_attribute(pygame.GL_MULTISAMPLESAMPLES, 4)
        try:
            gl_screen = pygame.display.set_mode(
                (width, height),
                pygame.OPENGL | pygame.DOUBLEBUF,
                vsync=1,
            )
            self.opengl_renderer = OpenGLRenderer((width, height))
            self.opengl_enabled = True
            self.opengl_init_error = ""
            return gl_screen
        except (pygame.error, OpenGLRendererError) as error:
            self.opengl_renderer = None
            self.opengl_enabled = False
            self.opengl_init_error = str(error)
            return pygame.display.set_mode((width, height))

    def _present_frame(self, dt: float) -> None:
        if self.opengl_enabled and self.opengl_renderer is not None:
            self.opengl_renderer.present(self.frame_surface, dt)
            pygame.display.flip()
            return
        self.screen.blit(self.frame_surface, (0, 0))
        pygame.display.flip()
