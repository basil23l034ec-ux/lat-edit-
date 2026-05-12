import os
import time

from flask import Flask, jsonify, request

try:
    import cv2
    import numpy as np
except Exception as exc:
    cv2 = None
    np = None
    print(f"OpenCV stack unavailable: {exc}")

try:
    from ultralytics import YOLO
except Exception as exc:
    YOLO = None
    print(f"Ultralytics unavailable: {exc}")


app = Flask(__name__)

MODEL_DIR = os.environ.get("SMART_TROLLEY_MODEL_DIR", os.getcwd())
PERSON_MODEL_PATH = os.environ.get("SMART_TROLLEY_PERSON_MODEL", os.path.join(MODEL_DIR, "yolov8n.pt"))
POSE_MODEL_PATH = os.environ.get("SMART_TROLLEY_POSE_MODEL", os.path.join(MODEL_DIR, "yolov8n-pose.pt"))
CONFIDENCE = float(os.environ.get("SMART_TROLLEY_CONFIDENCE", "0.35"))
IMAGE_SIZE = int(os.environ.get("SMART_TROLLEY_IMGSZ", "416"))

person_model = None
pose_model = None


def load_models():
    global person_model, pose_model
    if YOLO is None:
        return
    if pose_model is None:
        try:
            pose_model = YOLO(POSE_MODEL_PATH)
            print(f"Loaded pose model: {POSE_MODEL_PATH}")
        except Exception as exc:
            print(f"Could not load pose model: {exc}")
            pose_model = None
    if person_model is None:
        try:
            person_model = YOLO(PERSON_MODEL_PATH)
            print(f"Loaded person model: {PERSON_MODEL_PATH}")
        except Exception as exc:
            print(f"Could not load person model: {exc}")
            person_model = None


def pose_center_from_keypoints(keypoints):
    if keypoints is None or len(keypoints) < 17:
        return None
    body_indices = [5, 6, 11, 12]
    points = []
    confidences = []
    for idx in body_indices:
        point = keypoints[idx]
        if len(point) < 3:
            continue
        x, y, conf = float(point[0]), float(point[1]), float(point[2])
        if conf >= 0.35:
            points.append((x, y))
            confidences.append(conf)
    if len(points) < 2:
        return None
    return {
        "x": int(sum(p[0] for p in points) / len(points)),
        "y": int(sum(p[1] for p in points) / len(points)),
        "confidence": float(sum(confidences) / len(confidences)),
    }


def pose_bbox_from_keypoints(keypoints, frame_w, frame_h):
    if keypoints is None:
        return None
    visible = []
    for point in keypoints:
        if len(point) < 3:
            continue
        x, y, conf = float(point[0]), float(point[1]), float(point[2])
        if conf >= 0.25:
            visible.append((x, y))
    if len(visible) < 4:
        return None
    xs = [p[0] for p in visible]
    ys = [p[1] for p in visible]
    x1, y1 = int(max(0, min(xs))), int(max(0, min(ys)))
    x2, y2 = int(min(frame_w - 1, max(xs))), int(min(frame_h - 1, max(ys)))
    pad_x = int(max(8, (x2 - x1) * 0.18))
    pad_y = int(max(8, (y2 - y1) * 0.12))
    x = max(0, x1 - pad_x)
    y = max(0, y1 - pad_y)
    w = max(1, min(frame_w - x, (x2 - x1) + pad_x * 2))
    h = max(1, min(frame_h - y, (y2 - y1) + pad_y * 2))
    return {"x": int(x), "y": int(y), "w": int(w), "h": int(h)}


def detect_pose_people(frame):
    if pose_model is None:
        return []
    frame_h, frame_w = frame.shape[:2]
    people = []
    results = pose_model(frame, verbose=False, imgsz=IMAGE_SIZE)
    for result in results:
        boxes = getattr(result, "boxes", None)
        keypoints_obj = getattr(result, "keypoints", None)
        if boxes is None or keypoints_obj is None or keypoints_obj.data is None:
            continue
        keypoints_data = keypoints_obj.data.cpu().numpy()
        for idx, box in enumerate(boxes):
            conf = float(box.conf[0].item()) if getattr(box, "conf", None) is not None else 0.5
            if conf < CONFIDENCE or idx >= len(keypoints_data):
                continue
            pose_center = pose_center_from_keypoints(keypoints_data[idx])
            pose_bbox = pose_bbox_from_keypoints(keypoints_data[idx], frame_w, frame_h)
            if not pose_center or not pose_bbox:
                continue
            pose_bbox["score"] = conf
            pose_bbox["pose_center"] = {"x": pose_center["x"], "y": pose_center["y"]}
            pose_bbox["pose_confidence"] = pose_center["confidence"]
            people.append(pose_bbox)
    return people


def detect_person_boxes(frame):
    if person_model is None:
        return []
    people = []
    results = person_model(frame, verbose=False, imgsz=IMAGE_SIZE)
    for result in results:
        for box in result.boxes:
            cls_id = int(box.cls[0].item())
            if cls_id != 0:
                continue
            conf = float(box.conf[0].item()) if getattr(box, "conf", None) is not None else 1.0
            if conf < CONFIDENCE:
                continue
            x1, y1, x2, y2 = [int(v) for v in box.xyxy[0].tolist()]
            people.append({
                "x": x1,
                "y": y1,
                "w": max(1, x2 - x1),
                "h": max(1, y2 - y1),
                "score": conf,
            })
    return people


@app.route("/health")
def health():
    return jsonify({
        "status": "ok",
        "pose_model": pose_model is not None,
        "person_model": person_model is not None,
        "image_size": IMAGE_SIZE,
        "confidence": CONFIDENCE,
    })


@app.route("/infer", methods=["POST"])
def infer():
    if cv2 is None or np is None:
        return jsonify({"status": "error", "message": "OpenCV unavailable"}), 500
    if "frame" not in request.files:
        return jsonify({"status": "error", "message": "Missing frame file"}), 400

    started = time.time()
    data = np.frombuffer(request.files["frame"].read(), dtype=np.uint8)
    frame = cv2.imdecode(data, cv2.IMREAD_COLOR)
    if frame is None:
        return jsonify({"status": "error", "message": "Could not decode frame"}), 400

    mode = request.form.get("mode", "person")
    people = detect_pose_people(frame)
    backend = "yolov8n-pose"
    if not people:
        people = detect_person_boxes(frame)
        backend = "yolov8n"

    return jsonify({
        "status": "ok",
        "mode": mode,
        "backend": backend,
        "people": people,
        "frame_size": {"width": frame.shape[1], "height": frame.shape[0]},
        "latency_ms": round((time.time() - started) * 1000.0, 1),
    })


if __name__ == "__main__":
    load_models()
    port = int(os.environ.get("SMART_TROLLEY_PC_PORT", "7000"))
    app.run(host="0.0.0.0", port=port, threaded=True, debug=False)
