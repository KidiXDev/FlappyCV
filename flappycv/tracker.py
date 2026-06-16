from __future__ import annotations

import cv2 as cv
import mediapipe as mp


class FaceTracker:
    def __init__(self) -> None:
        # Initialize the MediaPipe Face Mesh model.
        # max_num_faces=1 limits tracking to one face.
        # refine_landmarks=True enables high-precision tracking around eyes, lips, and nose.
        self._face_mesh = mp.solutions.face_mesh.FaceMesh(
            max_num_faces=1,
            refine_landmarks=True,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        self._drawing = mp.solutions.drawing_utils
        self._drawing_styles = mp.solutions.drawing_styles
        self._mesh_connections = mp.solutions.face_mesh.FACEMESH_TESSELATION

    def nose_y(self, bgr_frame) -> tuple[float | None, object | None]:
        # OpenCV frames are in BGR; convert to RGB as required by MediaPipe.
        rgb = cv.cvtColor(bgr_frame, cv.COLOR_BGR2RGB)
        rgb.flags.writeable = False  # Optimize by marking image writeable flag as False.
        results = self._face_mesh.process(rgb)
        
        # If no face is detected, return None.
        if not results.multi_face_landmarks:
            return None, None
            
        landmarks = results.multi_face_landmarks[0]
        # Return the normalized Y-coordinate (0.0 to 1.0) of landmark 94 (nose tip/bridge center).
        return float(landmarks.landmark[94].y), landmarks

    def draw_landmarks(self, frame, landmarks) -> None:
        if landmarks is None:
            return
        self._drawing.draw_landmarks(
            image=frame,
            landmark_list=landmarks,
            connections=self._mesh_connections,
            landmark_drawing_spec=None,
            connection_drawing_spec=self._drawing_styles.get_default_face_mesh_tesselation_style(),
        )

    def close(self) -> None:
        self._face_mesh.close()

