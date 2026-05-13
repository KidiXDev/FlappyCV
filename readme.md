# Flappy Bird CV 🐦💻

A modern, interactive Flappy Bird clone where your **face** is the controller. Using Computer Vision and MediaPipe Face Mesh, this game tracks your head movement to navigate the bird through obstacles.

> [!IMPORTANT]
> This project is a **heavily modified** version of the original code from [pr28416/FlappyBirdCV](https://github.com/pr28416/FlappyBirdCV).

---

## 🌟 Features

- **Hands-Free Control**: Use your head movement (tracked via nose tip) to control the bird's vertical position.
- **Real-Time Processing**: Leverages MediaPipe Face Mesh for high-performance, low-latency tracking.
- **Dynamic Difficulty**: The game gets harder as you progress, with pipes spawning faster across different stages.
- **Visual Feedback**: Real-time overlay of the game on your camera feed.
- **Score System**: Track your progress with a live score and stage counter.

---

## 🚀 Getting Started

### Prerequisites

Ensure you have Python installed. Then, install the necessary dependencies:

```bash
pip install -r requirements.txt
```

### Installation

1. Clone this repository:
   ```bash
   git clone https://github.com/KidiXDev/FlappyCV.git
   cd FlappyCV
   ```

2. Run the game:
   ```bash
   python main.py
   ```

---

## 🎮 How to Play

1. **Position yourself**: Make sure you are in a well-lit area and your face is visible to the webcam.
2. **Move your head**: The bird follows the movement of your nose.
   - **Move up**: The bird goes up.
   - **Move down**: The bird goes down.
3. **Avoid obstacles**: Navigate through the gaps in the pipes.
4. **Survive**: As the stage increases, pipes will spawn more frequently.

> [!TIP]
> If the game doesn't detect your camera, you might need to change the camera index in `main.py` at line `14`:
> `VID_CAP = cv.VideoCapture(0)` (Change `1` to `0` or another index).

---

## 🛠️ Built With

- **[Pygame](https://www.pygame.org/)**: Game engine and rendering.
- **[MediaPipe](https://mediapipe.dev/)**: Face Mesh tracking.
- **[OpenCV](https://opencv.org/)**: Camera input and image processing.

---

## 📜 Credits

- **Original Concept**: [pr28416/FlappyBirdCV](https://github.com/pr28416/FlappyBirdCV)
- **Modifications**: Heavily optimized, UI improvements, and logic refactoring by KidiXDev.

---

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
