import subprocess
import sys
import os
import shutil

def build():
    print("Starting build process for FlappyBirdCV...")
    
    # 1. Clean previous builds
    for folder in ['build', 'dist']:
        if os.path.exists(folder):
            print(f"Cleaning {folder}...")
            shutil.rmtree(folder)

    # 2. Define PyInstaller command
    # We use --onedir for games as it's much faster to load and avoids temp file issues
    # We use --noconsole to hide the terminal window
    # We use --add-data to include assets and data folders
    
    cmd = [
        "pyinstaller",
        "--noconsole",
        "--onedir",
        "--name=FlappyBirdCV",
        "--add-data=assets;assets",
        "--add-data=flappycv/data;flappycv/data",
        "--collect-all=mediapipe",
        "--collect-all=cv2",
        "main.py"
    ]

    # Note: On Windows, use ';' as separator, on Linux/Mac use ':'
    if sys.platform != "win32":
        cmd[5] = "--add-data=assets:assets"
        cmd[6] = "--add-data=flappycv/data:flappycv/data"

    print(f"Running command: {' '.join(cmd)}")
    
    try:
        subprocess.run(cmd, check=True)
        print("\nBuild successful! Your game is in the 'dist/FlappyBirdCV' folder.")
        print("To distribute, simply zip the 'FlappyBirdCV' folder inside 'dist'.")
    except subprocess.CalledProcessError as e:
        print(f"\nBuild failed with error: {e}")
    except FileNotFoundError:
        print("\nError: PyInstaller not found. Please install it with: pip install pyinstaller")

if __name__ == "__main__":
    build()
