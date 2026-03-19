import sys
import os
import requests
from dotenv import load_dotenv
load_dotenv()

# =========================
# CONFIGURATION
# =========================
COMPRE_FACE_API_KEY = os.getenv("COMPRE_FACE_API_KEY", "")
if not COMPRE_FACE_API_KEY:
    raise RuntimeError("No COMPRE_FACE_API_KEY defined")

BASE_URL = "http://localhost:8000/api/v1/recognition"

# Recognition parameters
LIMIT = 1
PREDICTION_COUNT = 1
DET_PROB_THRESHOLD = 0.8

# =========================
# FUNCTION
# =========================
def recognize_face(image_path):
    url = f"{BASE_URL}/recognize"
    headers = {
        "x-api-key": COMPRE_FACE_API_KEY
    }
    params = {
        "limit": LIMIT,
        "prediction_count": PREDICTION_COUNT,
        "det_prob_threshold": DET_PROB_THRESHOLD
    }

    with open(image_path, "rb") as f:
        files = {"file": f}
        response = requests.post(url, headers=headers, params=params, files=files)

    if response.status_code != 200:
        print(f"[ERROR] API request failed: {response.text}")
        return

    data = response.json()

    # =========================
    # PARSE RESULT
    # =========================
    if not data.get("result"):
        print("No face detected.")
        return

    face = data["result"][0]

    if not face.get("subjects"):
        print("No match found.")
        return

    best_match = face["subjects"][0]
    name = best_match.get("subject", "Unknown")
    similarity = best_match.get("similarity", 0)

    print(f"Found: {name} with {similarity:.2f} similarity.")


# =========================
# MAIN
# =========================
def main():
    if len(sys.argv) != 2:
        print("Usage: python recognize.py <image_path>")
        return

    image_path = sys.argv[1]

    if not os.path.exists(image_path):
        print(f"[ERROR] File not found: {image_path}")
        return

    recognize_face(image_path)


if __name__ == "__main__":
    main()
