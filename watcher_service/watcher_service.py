import os
import time
import requests
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
from dotenv import load_dotenv
load_dotenv()

# =========================
# CONFIGURATION
# =========================
COMPRE_FACE_API_KEY = os.getenv("COMPRE_FACE_API_KEY", "")
if not COMPRE_FACE_API_KEY:
    raise RuntimeError("No COMPRE_FACE_API_KEY defined")

BASE_URL = "http://localhost:8000/api/v1/recognition"
GALLERY_PATH = r"C:\Users\Admin\Documents\DEV_TRAINING\20260319\gallery"

# Optional: detection probability threshold
DET_PROB_THRESHOLD = 0.8

# =========================
# API FUNCTIONS
# =========================
def create_subject(subject_name):
    url = f"{BASE_URL}/subjects"
    headers = {
        "Content-Type": "application/json",
        "x-api-key": COMPRE_FACE_API_KEY
    }
    data = {"subject": subject_name}

    response = requests.post(url, json=data, headers=headers)

    # CompreFace returns error if subject exists — ignore that
    if response.status_code in (200, 201):
        print(f"[INFO] Subject created: {subject_name}")
    else:
        print(f"[INFO] Subject may already exist: {subject_name} ({response.text})")


def upload_face(subject_name, file_path):
    url = f"{BASE_URL}/faces"
    headers = {
        "x-api-key": COMPRE_FACE_API_KEY
    }
    params = {
        "subject": subject_name,
        "det_prob_threshold": DET_PROB_THRESHOLD
    }

    with open(file_path, "rb") as f:
        files = {"file": f}
        response = requests.post(url, headers=headers, params=params, files=files)

    if response.status_code in (200, 201):
        print(f"[SUCCESS] Uploaded {file_path} to subject '{subject_name}'")
    else:
        print(f"[ERROR] Upload failed: {file_path} ({response.text})")


# =========================
# FILE WATCHER
# =========================
class ImageHandler(FileSystemEventHandler):
    def on_created(self, event):
        if event.is_directory:
            return

        file_path = event.src_path

        # Only process image files
        if not file_path.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
            return

        # Wait a bit to ensure file is fully written
        time.sleep(1)

        filename = os.path.basename(file_path)
        subject_name = os.path.splitext(filename)[0]

        print(f"[DETECTED] New image: {filename}")

        create_subject(subject_name)
        upload_face(subject_name, file_path)


# =========================
# MAIN
# =========================
def main():
    if not os.path.exists(GALLERY_PATH):
        print(f"[ERROR] Folder does not exist: {GALLERY_PATH}")
        return

    event_handler = ImageHandler()
    observer = Observer()
    observer.schedule(event_handler, GALLERY_PATH, recursive=False)

    print(f"[INFO] Watching folder: {GALLERY_PATH}")
    observer.start()

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
        print("\n[INFO] Stopped.")

    observer.join()


if __name__ == "__main__":
    main()
