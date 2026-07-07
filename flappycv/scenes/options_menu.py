from __future__ import annotations

from dataclasses import replace

import pygame

from ..config import (
    CAPTURE_CAMERA,
    CAPTURE_VIDEO,
    DIFFICULTY_EASY,
    DIFFICULTY_HARD,
    DIFFICULTY_LUNATIC,
    DIFFICULTY_NORMAL,
)
from ..scene_base import Scene
from ..ui.controls import Button, Selector, Slider, Toggle
from ..visuals import draw_menu_backdrop, draw_panel


class OptionsScene(Scene):
    def __init__(self, app) -> None:
        super().__init__(app)
        self.return_scene = "main_menu"
        self.local_settings = replace(self.app.settings)
        self.tick_seconds = 0.0

        width, height = self.app.window_size
        self.panel = pygame.Rect(0, 0, min(760, width - 80), min(680, height - 56))
        self.panel.center = (width // 2, height // 2)

        body_font = self.app.assets.fonts.body
        self.row_left = self.panel.left + 64
        row_right = self.panel.right - 64
        self.value_x = self.row_left + 286
        control_w = row_right - self.value_x
        self.row_h = 42
        self.first_row_y = self.panel.top + 108
        rows_count = 10
        bottom_safe_y = self.panel.bottom - 164
        available_rows_h = max(320, bottom_safe_y - self.first_row_y)
        self.row_gap = max(42, min(52, available_rows_h // rows_count))

        self.volume_slider = Slider(
            pygame.Rect(self.value_x, self.first_row_y, control_w, self.row_h),
            value=self.local_settings.master_volume,
            callback=self._on_volume_changed,
        )
        self.mute_toggle = Toggle(
            pygame.Rect(self.value_x, self.first_row_y + self.row_gap, 96, 42),
            value=self.local_settings.muted,
            callback=self._on_mute_changed,
        )
        self.landmarks_toggle = Toggle(
            pygame.Rect(self.value_x, self.first_row_y + self.row_gap * 2, 96, 42),
            value=self.local_settings.show_landmarks,
            callback=self._on_landmarks_changed,
        )
        self.fps_toggle = Toggle(
            pygame.Rect(self.value_x, self.first_row_y + self.row_gap * 3, 96, 42),
            value=self.local_settings.show_fps_counter,
            callback=self._on_fps_changed,
        )

        self.capture_mode_selector = Selector(
            pygame.Rect(self.value_x, self.first_row_y + self.row_gap * 4, control_w, self.row_h),
            items=["Camera", "Video File"],
            selected_index=0 if self.local_settings.capture_mode == CAPTURE_CAMERA else 1,
            callback=self._on_capture_mode_changed,
        )

        self.camera_values = self.app.available_cameras if self.app.available_cameras else [0]
        camera_labels = [f"Camera {idx}" for idx in self.camera_values]
        camera_selected = 0
        if self.local_settings.camera_index in self.camera_values:
            camera_selected = self.camera_values.index(self.local_settings.camera_index)
        self.camera_selector = Selector(
            pygame.Rect(self.value_x, self.first_row_y + self.row_gap * 5, control_w, self.row_h),
            items=camera_labels,
            selected_index=camera_selected,
            callback=self._on_camera_changed,
        )

        self.video_values = self.app.available_videos
        video_labels = [self._trim_video_label(path) for path in self.video_values] if self.video_values else ["No videos found"]
        video_selected = 0
        if self.local_settings.video_path in self.video_values:
            video_selected = self.video_values.index(self.local_settings.video_path)
        self.video_selector = Selector(
            pygame.Rect(self.value_x, self.first_row_y + self.row_gap * 6, control_w, self.row_h),
            items=video_labels,
            selected_index=video_selected,
            callback=self._on_video_changed,
        )
        difficulty_items = ["Easy", "Normal", "Hard", "Lunatic"]
        diff_to_index = {
            DIFFICULTY_EASY: 0,
            DIFFICULTY_NORMAL: 1,
            DIFFICULTY_HARD: 2,
            DIFFICULTY_LUNATIC: 3,
        }
        self.difficulty_selector = Selector(
            pygame.Rect(self.value_x, self.first_row_y + self.row_gap * 7, control_w, self.row_h),
            items=difficulty_items,
            selected_index=diff_to_index.get(self.local_settings.difficulty, 1),
            callback=self._on_difficulty_changed,
        )
        self.disable_boss_battle_toggle = Toggle(
            pygame.Rect(self.value_x, self.first_row_y + self.row_gap * 8, 96, 42),
            value=self.local_settings.disable_boss_battle,
            callback=self._on_disable_boss_battle_changed,
        )
        self.debug_toggle = Toggle(
            pygame.Rect(self.value_x, self.first_row_y + self.row_gap * 9, 96, 42),
            value=self.local_settings.debug_mode,
            callback=self._on_debug_mode_changed,
        )

        button_y = self.panel.bottom - 92
        self.back_button = Button(
            pygame.Rect(self.panel.left + 42, button_y, 220, 52),
            "Back",
            body_font,
            callback=self._go_back,
        )
        self.refresh_button = Button(
            pygame.Rect(self.panel.right - 262, button_y, 220, 52),
            "Rescan Devices",
            body_font,
            callback=self._refresh_devices,
        )

    def on_enter(self, **kwargs) -> None:
        self.return_scene = kwargs.get("return_scene", "main_menu")
        self.local_settings = replace(self.app.settings)
        self._sync_controls_from_settings()

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYUP and event.key == pygame.K_ESCAPE:
            self._go_back()
            return

        self.volume_slider.handle_event(event)
        self.mute_toggle.handle_event(event)
        self.landmarks_toggle.handle_event(event)
        self.fps_toggle.handle_event(event)
        self.capture_mode_selector.handle_event(event)
        self.camera_selector.handle_event(event)
        self.video_selector.handle_event(event)
        self.difficulty_selector.handle_event(event)
        self.disable_boss_battle_toggle.handle_event(event)
        self.debug_toggle.handle_event(event)
        self.back_button.handle_event(event)
        self.refresh_button.handle_event(event)

    def update(self, dt: float) -> None:
        self.tick_seconds += dt
        self.volume_slider.update(dt)
        self.mute_toggle.update(dt)
        self.landmarks_toggle.update(dt)
        self.fps_toggle.update(dt)
        self.capture_mode_selector.update(dt)
        self.camera_selector.update(dt)
        self.video_selector.update(dt)
        self.difficulty_selector.update(dt)
        self.disable_boss_battle_toggle.update(dt)
        self.debug_toggle.update(dt)
        self.back_button.update(dt)
        self.refresh_button.update(dt)

    def draw(self, surface: pygame.Surface) -> None:
        draw_menu_backdrop(surface, self.tick_seconds)
        draw_panel(surface, self.panel, alpha=195)

        fonts = self.app.assets.fonts
        title = fonts.heading.render("Options", True, (237, 250, 255))
        surface.blit(title, title.get_rect(center=(self.panel.centerx, self.panel.top + 64)))

        label_color = (209, 235, 250)
        labels = [
            "Master Volume",
            "Mute",
            "Show Face Mesh",
            "Show FPS Counter",
            "Capture Source",
            "Camera Device",
            "Video Capture",
            "Boss Difficulty",
            "Disable Boss Battle",
            "Debug Mode",
        ]
        for index, label in enumerate(labels):
            text = fonts.body.render(label, True, label_color)
            y = self.first_row_y + self.row_gap * index + 10
            surface.blit(text, (self.row_left, y))

        self.volume_slider.draw(surface)
        vol_text = fonts.small.render(f"{int(self.local_settings.master_volume * 100)}%", True, (255, 243, 196))
        surface.blit(vol_text, (self.volume_slider.rect.right + 8, self.volume_slider.rect.top + 10))

        self.mute_toggle.draw(surface)
        self.landmarks_toggle.draw(surface)
        self.fps_toggle.draw(surface)
        self.capture_mode_selector.draw(surface, fonts.body)

        if self.local_settings.capture_mode == CAPTURE_CAMERA:
            self.camera_selector.draw(surface, fonts.body)
            hint = "Using a live camera stream."
        else:
            self.video_selector.draw(surface, fonts.body)
            hint = "Drop video files in assets/videos to select here."
        self.difficulty_selector.draw(surface, fonts.body)
        self.disable_boss_battle_toggle.draw(surface)
        self.debug_toggle.draw(surface)

        hint_text = fonts.small.render(hint, True, (186, 222, 247))
        hint_y = min(self.debug_toggle.rect.bottom + 10, self.back_button.rect.top - hint_text.get_height() - 10)
        surface.blit(hint_text, (self.panel.left + 42, hint_y))

        renderer_label = "OpenGL GPU active" if self.app.opengl_enabled else "Software renderer active"
        renderer_color = (164, 230, 184) if self.app.opengl_enabled else (255, 204, 150)
        renderer_text = fonts.small.render(renderer_label, True, renderer_color)
        surface.blit(renderer_text, (self.panel.left + 42, hint_y + hint_text.get_height() + 8))

        self.back_button.draw(surface)
        self.refresh_button.draw(surface)

    def _refresh_devices(self) -> None:
        self.app.refresh_capture_options(scan_cameras=True)
        self.camera_values = self.app.available_cameras if self.app.available_cameras else [0]
        self.video_values = self.app.available_videos
        camera_labels = [f"Camera {idx}" for idx in self.camera_values]
        self.camera_selector.set_items(camera_labels, 0)
        video_labels = [self._trim_video_label(path) for path in self.video_values] if self.video_values else ["No videos found"]
        self.video_selector.set_items(video_labels, 0)
        self._sync_controls_from_settings()

    def _go_back(self) -> None:
        self.app.set_settings(self.local_settings, reconfigure_capture=False)
        self.app.save_settings()
        self.app.change_scene(self.return_scene)

    def _sync_controls_from_settings(self) -> None:
        self.volume_slider.value = self.local_settings.master_volume
        self.mute_toggle.value = self.local_settings.muted
        self.landmarks_toggle.value = self.local_settings.show_landmarks
        self.fps_toggle.value = self.local_settings.show_fps_counter
        self.capture_mode_selector.selected_index = 0 if self.local_settings.capture_mode == CAPTURE_CAMERA else 1
        self.disable_boss_battle_toggle.value = self.local_settings.disable_boss_battle
        self.debug_toggle.value = self.local_settings.debug_mode
        difficulty_to_index = {
            DIFFICULTY_EASY: 0,
            DIFFICULTY_NORMAL: 1,
            DIFFICULTY_HARD: 2,
            DIFFICULTY_LUNATIC: 3,
        }
        self.difficulty_selector.selected_index = difficulty_to_index.get(self.local_settings.difficulty, 1)

        if self.local_settings.camera_index in self.camera_values:
            self.camera_selector.selected_index = self.camera_values.index(self.local_settings.camera_index)
        else:
            self.local_settings.camera_index = self.camera_values[0]
            self.camera_selector.selected_index = 0

        if self.local_settings.video_path in self.video_values:
            self.video_selector.selected_index = self.video_values.index(self.local_settings.video_path)
        else:
            self.local_settings.video_path = self.video_values[0] if self.video_values else ""
            self.video_selector.selected_index = 0

    def _on_volume_changed(self, value: float) -> None:
        self.local_settings.master_volume = value
        self.app.preview_audio(self.local_settings)

    def _on_mute_changed(self, value: bool) -> None:
        self.local_settings.muted = value
        self.app.preview_audio(self.local_settings)

    def _on_landmarks_changed(self, value: bool) -> None:
        self.local_settings.show_landmarks = value

    def _on_fps_changed(self, value: bool) -> None:
        self.local_settings.show_fps_counter = value

    def _on_capture_mode_changed(self, index: int) -> None:
        if index == 0:
            self.local_settings.capture_mode = CAPTURE_CAMERA
        else:
            self.local_settings.capture_mode = CAPTURE_VIDEO
            if not self.video_values:
                self.local_settings.capture_mode = CAPTURE_CAMERA
                self.capture_mode_selector.selected_index = 0

    def _on_camera_changed(self, index: int) -> None:
        self.local_settings.camera_index = self.camera_values[index]

    def _on_video_changed(self, index: int) -> None:
        if self.video_values:
            self.local_settings.video_path = self.video_values[index]

    def _on_difficulty_changed(self, index: int) -> None:
        index = max(0, min(3, int(index)))
        values = [
            DIFFICULTY_EASY,
            DIFFICULTY_NORMAL,
            DIFFICULTY_HARD,
            DIFFICULTY_LUNATIC,
        ]
        self.local_settings.difficulty = values[index]

    def _on_disable_boss_battle_changed(self, value: bool) -> None:
        self.local_settings.disable_boss_battle = value

    def _on_debug_mode_changed(self, value: bool) -> None:
        self.local_settings.debug_mode = value

    @staticmethod
    def _trim_video_label(path: str) -> str:
        slash = path.replace("\\", "/")
        return slash.split("/")[-1]
