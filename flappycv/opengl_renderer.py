from __future__ import annotations

from ctypes import c_void_p

import pygame


class OpenGLRendererError(RuntimeError):
    """Raised when the OpenGL presenter cannot initialize."""


class OpenGLRenderer:
    """Uploads a pygame surface to a GL texture and presents it with post-FX."""

    def __init__(self, size: tuple[int, int]) -> None:
        try:
            from OpenGL import GL
            from OpenGL.GL import shaders
        except Exception as exc:
            raise OpenGLRendererError("PyOpenGL is not available") from exc

        self.GL = GL
        self.shaders = shaders
        self.width = int(size[0])
        self.height = int(size[1])
        self.time_seconds = 0.0
        self.effect_strength = 0.35

        self._program: int | None = None
        self._texture: int | None = None
        self._vbo: int | None = None
        self._attr_pos = -1
        self._attr_uv = -1
        self._uniform_scene = -1
        self._uniform_resolution = -1
        self._uniform_time = -1
        self._uniform_strength = -1

        self._init_gl()

    def present(self, frame: pygame.Surface, dt: float) -> None:
        if self._program is None or self._texture is None or self._vbo is None:
            return

        self.time_seconds += max(0.0, float(dt))
        texture_bytes = pygame.image.tobytes(frame, "RGBA", True)

        GL = self.GL
        GL.glBindTexture(GL.GL_TEXTURE_2D, self._texture)
        GL.glTexSubImage2D(
            GL.GL_TEXTURE_2D,
            0,
            0,
            0,
            self.width,
            self.height,
            GL.GL_RGBA,
            GL.GL_UNSIGNED_BYTE,
            texture_bytes,
        )

        GL.glClear(GL.GL_COLOR_BUFFER_BIT)
        GL.glUseProgram(self._program)
        GL.glUniform1i(self._uniform_scene, 0)
        GL.glUniform2f(self._uniform_resolution, float(self.width), float(self.height))
        GL.glUniform1f(self._uniform_time, self.time_seconds)
        GL.glUniform1f(self._uniform_strength, self.effect_strength)

        GL.glActiveTexture(GL.GL_TEXTURE0)
        GL.glBindTexture(GL.GL_TEXTURE_2D, self._texture)

        stride = 4 * 4  # 4 floats (x, y, u, v)
        GL.glBindBuffer(GL.GL_ARRAY_BUFFER, self._vbo)
        GL.glEnableVertexAttribArray(self._attr_pos)
        GL.glVertexAttribPointer(self._attr_pos, 2, GL.GL_FLOAT, GL.GL_FALSE, stride, c_void_p(0))
        GL.glEnableVertexAttribArray(self._attr_uv)
        GL.glVertexAttribPointer(self._attr_uv, 2, GL.GL_FLOAT, GL.GL_FALSE, stride, c_void_p(8))
        GL.glDrawArrays(GL.GL_TRIANGLE_STRIP, 0, 4)
        GL.glDisableVertexAttribArray(self._attr_pos)
        GL.glDisableVertexAttribArray(self._attr_uv)
        GL.glBindBuffer(GL.GL_ARRAY_BUFFER, 0)
        GL.glUseProgram(0)

    def resize(self, size: tuple[int, int]) -> None:
        self.width = int(size[0])
        self.height = int(size[1])
        if self._texture is None:
            return

        GL = self.GL
        GL.glViewport(0, 0, self.width, self.height)
        GL.glBindTexture(GL.GL_TEXTURE_2D, self._texture)
        GL.glTexImage2D(
            GL.GL_TEXTURE_2D,
            0,
            GL.GL_RGBA,
            self.width,
            self.height,
            0,
            GL.GL_RGBA,
            GL.GL_UNSIGNED_BYTE,
            None,
        )

    def shutdown(self) -> None:
        GL = self.GL
        if self._vbo is not None:
            GL.glDeleteBuffers(1, [self._vbo])
            self._vbo = None
        if self._texture is not None:
            GL.glDeleteTextures([self._texture])
            self._texture = None
        if self._program is not None:
            GL.glDeleteProgram(self._program)
            self._program = None

    def _init_gl(self) -> None:
        GL = self.GL

        vertex_src = """
        #version 120
        attribute vec2 a_position;
        attribute vec2 a_uv;
        varying vec2 v_uv;

        void main() {
            v_uv = a_uv;
            gl_Position = vec4(a_position, 0.0, 1.0);
        }
        """

        fragment_src = """
        #version 120
        uniform sampler2D u_scene;
        uniform float u_time;
        uniform float u_effect_strength;
        varying vec2 v_uv;

        float hash(vec2 p) {
            return fract(sin(dot(p, vec2(127.1, 311.7)) + u_time * 3.1) * 43758.5453123);
        }

        void main() {
            vec2 uv = v_uv;
            vec2 centered = uv - vec2(0.5, 0.5);
            float radius = dot(centered, centered);

            vec3 color = texture2D(u_scene, uv).rgb;

            float vignette = smoothstep(0.52, 0.08, radius);
            color *= mix(1.0, vignette, 0.16 + 0.12 * u_effect_strength);

            // Keep grain subtle to avoid noisy camera frames.
            float grain = (hash(uv * 640.0 + u_time * 0.17) - 0.5) * (0.010 + 0.012 * u_effect_strength);
            color += grain;

            // Mild center lift.
            float glow = smoothstep(0.45, 0.0, radius) * (0.012 + 0.012 * u_effect_strength);
            color += vec3(glow);

            gl_FragColor = vec4(clamp(color, 0.0, 1.0), 1.0);
        }
        """

        try:
            self._program = self.shaders.compileProgram(
                self.shaders.compileShader(vertex_src, GL.GL_VERTEX_SHADER),
                self.shaders.compileShader(fragment_src, GL.GL_FRAGMENT_SHADER),
            )
        except Exception as exc:
            raise OpenGLRendererError(f"OpenGL shader compilation failed: {exc}") from exc

        GL.glUseProgram(self._program)

        self._attr_pos = GL.glGetAttribLocation(self._program, "a_position")
        self._attr_uv = GL.glGetAttribLocation(self._program, "a_uv")
        self._uniform_scene = GL.glGetUniformLocation(self._program, "u_scene")
        self._uniform_resolution = GL.glGetUniformLocation(self._program, "u_resolution")
        self._uniform_time = GL.glGetUniformLocation(self._program, "u_time")
        self._uniform_strength = GL.glGetUniformLocation(self._program, "u_effect_strength")

        if self._attr_pos < 0 or self._attr_uv < 0:
            raise OpenGLRendererError("OpenGL shader attributes are unavailable")

        self._texture = GL.glGenTextures(1)
        GL.glBindTexture(GL.GL_TEXTURE_2D, self._texture)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_WRAP_S, GL.GL_CLAMP_TO_EDGE)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_WRAP_T, GL.GL_CLAMP_TO_EDGE)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MIN_FILTER, GL.GL_LINEAR)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MAG_FILTER, GL.GL_LINEAR)
        GL.glTexImage2D(
            GL.GL_TEXTURE_2D,
            0,
            GL.GL_RGBA,
            self.width,
            self.height,
            0,
            GL.GL_RGBA,
            GL.GL_UNSIGNED_BYTE,
            None,
        )

        # x, y, u, v for a fullscreen quad
        vertices = [
            -1.0,
            -1.0,
            0.0,
            0.0,
            1.0,
            -1.0,
            1.0,
            0.0,
            -1.0,
            1.0,
            0.0,
            1.0,
            1.0,
            1.0,
            1.0,
            1.0,
        ]

        self._vbo = GL.glGenBuffers(1)
        GL.glBindBuffer(GL.GL_ARRAY_BUFFER, self._vbo)
        GL.glBufferData(
            GL.GL_ARRAY_BUFFER,
            len(vertices) * 4,
            (GL.GLfloat * len(vertices))(*vertices),
            GL.GL_STATIC_DRAW,
        )
        GL.glBindBuffer(GL.GL_ARRAY_BUFFER, 0)

        GL.glDisable(GL.GL_DEPTH_TEST)
        GL.glDisable(GL.GL_CULL_FACE)
        GL.glDisable(GL.GL_BLEND)
        GL.glViewport(0, 0, self.width, self.height)
        GL.glClearColor(0.0, 0.0, 0.0, 1.0)
        GL.glUseProgram(0)
