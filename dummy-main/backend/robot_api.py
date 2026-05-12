from flask import Blueprint, Response, jsonify, request
import os
import threading
import time
from backend.voice import set_language, speak_once

try:
    from backend.remote_vision_client import RemoteVisionClient
except ImportError:
    from remote_vision_client import RemoteVisionClient

robot_bp = Blueprint("robot", __name__)

PWM_MAX = 65535
current_speed = 36000
MIN_DRIVE_SPEED = 26000
MAX_DRIVE_SPEED = 52000
FL_IN1 = 0
FL_IN2 = 1
FR_IN1 = 2
FR_IN2 = 3
FL_EN = 4
FR_EN = 5
RL_IN1 = 6
RL_IN2 = 7
RR_IN1 = 8
RR_IN2 = 9
RL_EN = 10
RR_EN = 11
MOTOR_POLARITY = {
    "fl": int(os.environ.get("SMART_TROLLEY_FL_POLARITY", "-1")),
    "fr": int(os.environ.get("SMART_TROLLEY_FR_POLARITY", "-1")),
    "rl": int(os.environ.get("SMART_TROLLEY_RL_POLARITY", "-1")),
    "rr": int(os.environ.get("SMART_TROLLEY_RR_POLARITY", "-1")),
}
VISION_MODE = os.environ.get("SMART_TROLLEY_VISION_MODE", "local").strip().lower()
PC_VISION_URL = os.environ.get("SMART_TROLLEY_PC_VISION_URL", "").strip()
REMOTE_TIMEOUT = float(os.environ.get("SMART_TROLLEY_REMOTE_TIMEOUT", "1.5"))
REMOTE_VISION_ENABLED = VISION_MODE in ("remote", "auto") and bool(PC_VISION_URL)
LOCAL_VISION_ENABLED = VISION_MODE != "remote"
LIDAR_STOP_DISTANCE_M = float(os.environ.get("SMART_TROLLEY_LIDAR_STOP_M", "0.45"))
FOLLOW_STOP_HEIGHT_RATIO = float(os.environ.get("SMART_TROLLEY_FOLLOW_STOP_HEIGHT_RATIO", "0.86"))
FOLLOW_SLOW_HEIGHT_RATIO = float(os.environ.get("SMART_TROLLEY_FOLLOW_SLOW_HEIGHT_RATIO", "0.76"))
FOLLOW_STEER_DEADBAND = float(os.environ.get("SMART_TROLLEY_FOLLOW_STEER_DEADBAND", "0.13"))
FOLLOW_HARD_STEER = float(os.environ.get("SMART_TROLLEY_FOLLOW_HARD_STEER", "0.34"))

pca = None
remote_vision = RemoteVisionClient(PC_VISION_URL, timeout=REMOTE_TIMEOUT) if REMOTE_VISION_ENABLED else None

try:
    import board
    import busio
    from adafruit_pca9685 import PCA9685

    i2c = busio.I2C(board.SCL, board.SDA)
    pca = PCA9685(i2c)
    pca.frequency = 1000
except Exception as e:
    print(f"PCA9685 Motor Driver could not be loaded: {e}")

try:
    import cv2
    import numpy as np
except Exception as e:
    cv2 = None
    np = None
    print(f"OpenCV stack not available: {e}")

try:
    from ultralytics import YOLO
except Exception:
    YOLO = None


cap = None
camera_index = None
state_lock = threading.Lock()

robot_state = {
    "camera_on": False,
    "follow_enabled": False,
    "detection_mode": "idle",  # idle, person, color, center
    "target_locked": False,
    "target_source": "none",   # none, person, manual_color
    "status": "Camera idle",
    "frame_size": {"width": 320, "height": 240},
    "last_bbox": None,
    "last_center": None,
    "manual_hsv": None,
    "last_seen_ts": 0.0,
    "motor_command": "stop",
    "motor_polarity": dict(MOTOR_POLARITY),
    "tracker_active": False,
    "tracker_backend": "yolo_pose_identity",
    "detector_backend": "hog",
    "frame_counter": 0,
    "detect_interval": 1,
    "lock_confidence": 0.0,
    "lost_frames": 0,
    "lock_grace_seconds": 2.5,
    "fps": 0.0,
    "last_frame_ts": 0.0,
    "center_error": {"x": 0.0, "y": 0.0},
    "speed_percent": 0.0,
    "distance_ratio": 0.0,
    "distance_state": "unknown",
    "pose_enabled": False,
    "pose_center": None,
    "pose_confidence": 0.0,
    "vision_mode": VISION_MODE,
    "remote_vision_url": PC_VISION_URL if REMOTE_VISION_ENABLED else "",
    "remote_vision_ok": False,
    "remote_latency_ms": 0.0,
    "remote_error": None,
    "lidar_front_m": None,
    "lidar_min_m": None,
    "lidar_last_ts": 0.0,
    "obstacle_state": "unknown",
    "lidar_stop_distance_m": LIDAR_STOP_DISTANCE_M,
}

person_detector = None
yolo_model = None
pose_model = None
centroid_track = {
    "bbox": None,
    "last_seen": 0.0,
}
target_lock = {
    "bbox": None,
    "center": None,
    "area": None,
    "aspect": None,
    "hist": None,
    "velocity": {"x": 0.0, "y": 0.0},
    "updated_at": 0.0,
}
follow_control = {
    "smoothed_height_ratio": None,
    "smoothed_center_x": None,
    "last_command": "stop",
    "last_command_ts": 0.0,
}
if cv2 is not None and LOCAL_VISION_ENABLED:
    try:
        person_detector = cv2.HOGDescriptor()
        person_detector.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
    except Exception as e:
        print(f"Person detector could not be initialized: {e}")
        person_detector = None

if YOLO is not None and LOCAL_VISION_ENABLED:
    try:
        yolo_model = YOLO("yolov8n.pt")
    except Exception as e:
        print(f"YOLO model could not be initialized: {e}")
        yolo_model = None
    try:
        pose_model = YOLO("yolov8n-pose.pt")
        robot_state["pose_enabled"] = True
    except Exception as e:
        print(f"YOLO pose model could not be initialized: {e}")
        pose_model = None
else:
    yolo_model = None
    pose_model = None


def _snapshot_state():
    with state_lock:
        snap = dict(robot_state)
        if snap["last_bbox"] is not None:
            snap["last_bbox"] = dict(snap["last_bbox"])
        if snap["last_center"] is not None:
            snap["last_center"] = dict(snap["last_center"])
        if snap["frame_size"] is not None:
            snap["frame_size"] = dict(snap["frame_size"])
        if snap["manual_hsv"] is not None:
            snap["manual_hsv"] = dict(snap["manual_hsv"])
        if snap.get("center_error") is not None:
            snap["center_error"] = dict(snap["center_error"])
        if snap.get("pose_center") is not None:
            snap["pose_center"] = dict(snap["pose_center"])
        return snap


def _set_state(**kwargs):
    with state_lock:
        robot_state.update(kwargs)


def _speed_to_percent(speed_value):
    return round((max(0, min(PWM_MAX, speed_value)) / PWM_MAX) * 100, 1)


def _set_drive_speed(percent):
    global current_speed
    percent = max(0.0, min(100.0, float(percent)))
    if percent <= 0:
        current_speed = 0
    else:
        scaled = MIN_DRIVE_SPEED + ((MAX_DRIVE_SPEED - MIN_DRIVE_SPEED) * (percent / 100.0))
        current_speed = int(max(MIN_DRIVE_SPEED, min(MAX_DRIVE_SPEED, scaled)))
    _set_state(speed_percent=_speed_to_percent(current_speed))


def _lidar_blocked():
    snap = _snapshot_state()
    last_ts = float(snap.get("lidar_last_ts", 0.0) or 0.0)
    if last_ts <= 0 or time.time() - last_ts > 1.2:
        return False
    front_m = snap.get("lidar_front_m")
    min_m = snap.get("lidar_min_m")
    if front_m is not None and float(front_m) > 0.0:
        return float(front_m) <= LIDAR_STOP_DISTANCE_M
    if min_m is not None and float(min_m) > 0.0:
        return float(min_m) <= LIDAR_STOP_DISTANCE_M
    return False


def _reset_follow_control():
    follow_control.update({
        "smoothed_height_ratio": None,
        "smoothed_center_x": None,
        "last_command": "stop",
        "last_command_ts": 0.0,
    })


def _polarity_for_wheel(wheel):
    return 1 if int(MOTOR_POLARITY.get(wheel, 1)) >= 0 else -1


def motor(in1, in2, en, direction, wheel=None):
    if not pca:
        return
    try:
        if wheel and _polarity_for_wheel(wheel) < 0:
            if direction == "forward":
                direction = "backward"
            elif direction == "backward":
                direction = "forward"
        if direction == "forward":
            pca.channels[in1].duty_cycle = PWM_MAX
            pca.channels[in2].duty_cycle = 0
        elif direction == "backward":
            pca.channels[in1].duty_cycle = 0
            pca.channels[in2].duty_cycle = PWM_MAX
        pca.channels[en].duty_cycle = current_speed
    except Exception:
        pass


def stop_all():
    if pca:
        try:
            for i in range(12):
                pca.channels[i].duty_cycle = 0
        except Exception:
            pass
    _set_drive_speed(0)
    _set_state(motor_command="stop")


def forward(speed=55):
    _set_drive_speed(speed)
    motor(FL_IN1, FL_IN2, FL_EN, "forward", "fl")
    motor(FR_IN1, FR_IN2, FR_EN, "forward", "fr")
    motor(RL_IN1, RL_IN2, RL_EN, "forward", "rl")
    motor(RR_IN1, RR_IN2, RR_EN, "forward", "rr")
    _set_state(motor_command="forward")


def left(speed=42):
    _set_drive_speed(speed)
    motor(FL_IN1, FL_IN2, FL_EN, "backward", "fl")
    motor(RL_IN1, RL_IN2, RL_EN, "backward", "rl")
    motor(FR_IN1, FR_IN2, FR_EN, "forward", "fr")
    motor(RR_IN1, RR_IN2, RR_EN, "forward", "rr")
    _set_state(motor_command="left")


def right(speed=42):
    _set_drive_speed(speed)
    motor(FL_IN1, FL_IN2, FL_EN, "forward", "fl")
    motor(RL_IN1, RL_IN2, RL_EN, "forward", "rl")
    motor(FR_IN1, FR_IN2, FR_EN, "backward", "fr")
    motor(RR_IN1, RR_IN2, RR_EN, "backward", "rr")
    _set_state(motor_command="right")


def _open_camera():
    global cap, camera_index
    if cv2 is None:
        _set_state(camera_on=False, status="OpenCV not installed")
        return False

    if cap is not None and cap.isOpened():
        _set_state(camera_on=True, status=f"Camera live on /dev/video{camera_index if camera_index is not None else 0}")
        return True

    for i in range(4):
        try:
            temp_cap = cv2.VideoCapture(i)
            if temp_cap.isOpened():
                temp_cap.set(cv2.CAP_PROP_FRAME_WIDTH, 320)
                temp_cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 240)
                try:
                    temp_cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                except Exception:
                    pass
                cap = temp_cap
                camera_index = i
                _set_state(camera_on=True, status=f"Camera live on /dev/video{i}")
                print(f"Camera opened at /dev/video{i}")
                return True
            temp_cap.release()
        except Exception:
            pass

    cap = None
    camera_index = None
    _set_state(camera_on=False, status="No Pi camera found")
    print("Camera not available, using fallback frame")
    return False


def _close_camera():
    global cap, camera_index
    if cap is not None:
        try:
            cap.release()
        except Exception:
            pass
    cap = None
    camera_index = None
    stop_all()
    _set_state(
        camera_on=False,
        follow_enabled=False,
        detection_mode="idle",
        target_locked=False,
        target_source="none",
        last_bbox=None,
        last_center=None,
        manual_hsv=None,
        status="Camera stopped",
        tracker_active=False,
        center_error={"x": 0.0, "y": 0.0},
        speed_percent=0.0,
        distance_ratio=0.0,
        distance_state="unknown",
    )
    _reset_follow_control()
    _clear_target_lock()


def init_camera():
    _open_camera()


def _blank_frame(message="Camera unavailable"):
    if cv2 is None or np is None:
        return None
    frame = np.zeros((240, 320, 3), dtype=np.uint8)
    cv2.putText(frame, message, (18, 120), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 180, 255), 2)
    return frame


def _clip_bbox(x, y, w, h, frame_w, frame_h):
    x = max(0, min(x, frame_w - 1))
    y = max(0, min(y, frame_h - 1))
    w = max(1, min(w, frame_w - x))
    h = max(1, min(h, frame_h - y))
    return int(x), int(y), int(w), int(h)


def _bbox_center(bbox):
    return {
        "x": int(bbox["x"] + bbox["w"] / 2),
        "y": int(bbox["y"] + bbox["h"] / 2),
    }


def _distance_sq(p1, p2):
    return ((p1["x"] - p2["x"]) ** 2) + ((p1["y"] - p2["y"]) ** 2)


def _bbox_area(bbox):
    return max(1, int(bbox["w"]) * int(bbox["h"]))


def _bbox_iou(a, b):
    if not a or not b:
        return 0.0
    ax2 = a["x"] + a["w"]
    ay2 = a["y"] + a["h"]
    bx2 = b["x"] + b["w"]
    by2 = b["y"] + b["h"]
    ix1 = max(a["x"], b["x"])
    iy1 = max(a["y"], b["y"])
    ix2 = min(ax2, bx2)
    iy2 = min(ay2, by2)
    iw = max(0, ix2 - ix1)
    ih = max(0, iy2 - iy1)
    intersection = iw * ih
    union = _bbox_area(a) + _bbox_area(b) - intersection
    return float(intersection / union) if union > 0 else 0.0


def _expand_bbox(bbox, frame_w, frame_h, scale=0.08):
    pad_x = int(bbox["w"] * scale)
    pad_y = int(bbox["h"] * scale)
    x, y, w, h = _clip_bbox(
        bbox["x"] - pad_x,
        bbox["y"] - pad_y,
        bbox["w"] + (pad_x * 2),
        bbox["h"] + (pad_y * 2),
        frame_w,
        frame_h,
    )
    return {"x": x, "y": y, "w": w, "h": h}


def _appearance_histogram(frame, bbox):
    if cv2 is None or np is None or frame is None or not bbox:
        return None
    frame_h, frame_w = frame.shape[:2]
    box = _expand_bbox(bbox, frame_w, frame_h)
    roi = frame[box["y"]:box["y"] + box["h"], box["x"]:box["x"] + box["w"]]
    if roi.size == 0:
        return None
    hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
    hist = cv2.calcHist([hsv], [0, 1], None, [24, 24], [0, 180, 35, 256])
    cv2.normalize(hist, hist, 0, 1, cv2.NORM_MINMAX)
    return hist


def _appearance_similarity(frame, bbox):
    locked_hist = target_lock.get("hist")
    if locked_hist is None:
        return 0.5
    candidate_hist = _appearance_histogram(frame, bbox)
    if candidate_hist is None:
        return 0.0
    try:
        score = cv2.compareHist(locked_hist, candidate_hist, cv2.HISTCMP_CORREL)
    except Exception:
        return 0.0
    return max(0.0, min(1.0, float((score + 1.0) / 2.0)))


def _predicted_target_center(now=None):
    center = target_lock.get("center")
    if not center:
        return None
    now = time.time() if now is None else now
    dt = max(0.0, min(0.9, now - float(target_lock.get("updated_at", 0.0) or 0.0)))
    velocity = target_lock.get("velocity") or {"x": 0.0, "y": 0.0}
    return {
        "x": int(center["x"] + float(velocity.get("x", 0.0)) * dt),
        "y": int(center["y"] + float(velocity.get("y", 0.0)) * dt),
    }


def _target_match_confidence(box, frame=None):
    locked_bbox = target_lock.get("bbox")
    locked_center = target_lock.get("center")
    if not locked_bbox or not locked_center:
        return float(box.get("score", 0.5))

    frame_w = robot_state.get("frame_size", {}).get("width", 320)
    frame_h = robot_state.get("frame_size", {}).get("height", 240)
    diag = max(1.0, (frame_w ** 2 + frame_h ** 2) ** 0.5)
    center = _bbox_center(box)
    predicted_center = _predicted_target_center()
    reference_center = predicted_center or locked_center

    dist = (_distance_sq(center, reference_center) ** 0.5) / diag
    distance_score = 1.0 - min(1.0, dist * 2.2)
    iou_score = _bbox_iou(box, locked_bbox)
    appearance_score = _appearance_similarity(frame, box) if frame is not None else 0.5

    locked_area = target_lock.get("area")
    area_score = 0.5
    if locked_area:
        area_score = min(_bbox_area(box), locked_area) / max(_bbox_area(box), locked_area)

    locked_aspect = target_lock.get("aspect")
    aspect_score = 0.5
    if locked_aspect:
        aspect = float(box["w"] / max(1, box["h"]))
        aspect_score = min(aspect, locked_aspect) / max(aspect, locked_aspect)

    detector_score = max(0.0, min(1.0, float(box.get("score", 0.5))))
    return (
        appearance_score * 0.34
        + distance_score * 0.24
        + iou_score * 0.20
        + area_score * 0.10
        + aspect_score * 0.07
        + detector_score * 0.05
    )


def _is_same_locked_target(box, frame=None, strict=True):
    locked_bbox = target_lock.get("bbox")
    if not locked_bbox:
        return True

    confidence = _target_match_confidence(box, frame=frame)
    appearance = _appearance_similarity(frame, box) if frame is not None else 0.5
    iou = _bbox_iou(box, locked_bbox)

    center = _bbox_center(box)
    reference_center = _predicted_target_center() or target_lock.get("center")
    frame_w = robot_state.get("frame_size", {}).get("width", 320)
    frame_h = robot_state.get("frame_size", {}).get("height", 240)
    diag = max(1.0, (frame_w ** 2 + frame_h ** 2) ** 0.5)
    dist = ((_distance_sq(center, reference_center) ** 0.5) / diag) if reference_center else 0.0

    if strict:
        return confidence >= 0.56 and appearance >= 0.42 and (iou >= 0.08 or dist <= 0.22)
    return confidence >= 0.48 and appearance >= 0.34 and (iou >= 0.04 or dist <= 0.28)


def _update_target_lock(frame, bbox, confidence=1.0):
    now = time.time()
    previous_center = target_lock.get("center")
    previous_ts = float(target_lock.get("updated_at", 0.0) or 0.0)
    center = _bbox_center(bbox)
    area = _bbox_area(bbox)
    aspect = float(bbox["w"] / max(1, bbox["h"]))
    hist = _appearance_histogram(frame, bbox)
    velocity = {"x": 0.0, "y": 0.0}
    if previous_center and previous_ts > 0:
        dt = max(0.001, min(1.0, now - previous_ts))
        old_velocity = target_lock.get("velocity") or {"x": 0.0, "y": 0.0}
        measured_velocity = {
            "x": (center["x"] - previous_center["x"]) / dt,
            "y": (center["y"] - previous_center["y"]) / dt,
        }
        velocity = {
            "x": (float(old_velocity.get("x", 0.0)) * 0.55) + (measured_velocity["x"] * 0.45),
            "y": (float(old_velocity.get("y", 0.0)) * 0.55) + (measured_velocity["y"] * 0.45),
        }
    target_lock.update({
        "bbox": dict(bbox),
        "center": center,
        "area": area,
        "aspect": aspect,
        "hist": hist if hist is not None else target_lock.get("hist"),
        "velocity": velocity,
        "updated_at": now,
    })
    _set_state(lock_confidence=round(float(max(0.0, min(1.0, confidence))), 3), lost_frames=0)


def _clear_target_lock():
    target_lock.update({
        "bbox": None,
        "center": None,
        "area": None,
        "aspect": None,
        "hist": None,
        "velocity": {"x": 0.0, "y": 0.0},
        "updated_at": 0.0,
    })
    _set_state(lock_confidence=0.0, lost_frames=0)


def _remote_detect_people(frame, mode="person"):
    if remote_vision is None or cv2 is None:
        return None

    response = remote_vision.infer(frame, cv2, mode=mode)
    if not response or response.get("status") != "ok":
        _set_state(
            remote_vision_ok=False,
            remote_latency_ms=remote_vision.last_latency_ms,
            remote_error=remote_vision.last_error or "Remote inference failed",
        )
        return None

    people = []
    for raw_box in response.get("people", []):
        try:
            box = {
                "x": int(raw_box["x"]),
                "y": int(raw_box["y"]),
                "w": int(raw_box["w"]),
                "h": int(raw_box["h"]),
                "score": float(raw_box.get("score", 0.5)),
            }
            if raw_box.get("pose_center"):
                box["pose_center"] = {
                    "x": int(raw_box["pose_center"]["x"]),
                    "y": int(raw_box["pose_center"]["y"]),
                }
            if raw_box.get("pose_confidence") is not None:
                box["pose_confidence"] = float(raw_box.get("pose_confidence", 0.0))
            people.append(box)
        except (KeyError, TypeError, ValueError):
            continue

    backend = response.get("backend", "remote")
    _set_state(
        detector_backend=f"remote:{backend}",
        remote_vision_ok=True,
        remote_latency_ms=response.get("latency_ms", remote_vision.last_latency_ms),
        remote_error=None,
        pose_enabled=any("pose_center" in box for box in people),
    )
    return people


def _detect_people(frame):
    boxes_out = []
    if REMOTE_VISION_ENABLED:
        remote_people = _remote_detect_people(frame, mode="person")
        if remote_people is not None:
            if remote_people or not LOCAL_VISION_ENABLED:
                return remote_people

    if yolo_model is not None:
        try:
            results = yolo_model(frame, verbose=False, imgsz=320)
            for result in results:
                for box in result.boxes:
                    cls_id = int(box.cls[0].item())
                    if cls_id != 0:
                        continue
                    conf = float(box.conf[0].item()) if getattr(box, "conf", None) is not None else 1.0
                    if conf < 0.35:
                        continue
                    x1, y1, x2, y2 = [int(v) for v in box.xyxy[0].tolist()]
                    w = max(1, x2 - x1)
                    h = max(1, y2 - y1)
                    boxes_out.append({"x": x1, "y": y1, "w": w, "h": h, "score": conf})
            if boxes_out:
                _set_state(detector_backend="yolo")
                return boxes_out
        except Exception:
            pass

    if person_detector is None:
        return []
    try:
        boxes, weights = person_detector.detectMultiScale(
            frame,
            winStride=(8, 8),
            padding=(8, 8),
            scale=1.05,
        )
    except Exception:
        return []

    if len(boxes) == 0:
        return []

    _set_state(detector_backend="hog")
    for idx, (x, y, w, h) in enumerate(boxes):
        score = float(weights[idx]) if weights is not None and idx < len(weights) else 0.5
        if score < 0.35:
            continue
        boxes_out.append({"x": int(x), "y": int(y), "w": int(w), "h": int(h), "score": score})
    return boxes_out


def _candidate_lock_score(box, frame=None, tap_point=None, reference_center=None):
    frame_w = robot_state.get("frame_size", {}).get("width", 320)
    frame_h = robot_state.get("frame_size", {}).get("height", 240)
    center = _bbox_center(box)
    score = float(box.get("score", 0.5)) * 0.18

    if tap_point:
        max_dist = max(1.0, (frame_w ** 2 + frame_h ** 2) ** 0.5)
        dist = (_distance_sq(center, tap_point) ** 0.5) / max_dist
        contains = (
            tap_point["x"] >= box["x"]
            and tap_point["x"] <= (box["x"] + box["w"])
            and tap_point["y"] >= box["y"]
            and tap_point["y"] <= (box["y"] + box["h"])
        )
        score += (0.38 if contains else 0.0) + ((1.0 - min(1.0, dist)) * 0.22)

    locked_bbox = target_lock.get("bbox")
    locked_center = target_lock.get("center") or reference_center
    if locked_bbox:
        score += _bbox_iou(box, locked_bbox) * 0.23
    if locked_center:
        max_dist = max(1.0, (frame_w ** 2 + frame_h ** 2) ** 0.5)
        dist = (_distance_sq(center, locked_center) ** 0.5) / max_dist
        score += (1.0 - min(1.0, dist)) * 0.17

    locked_area = target_lock.get("area")
    if locked_area:
        ratio = min(_bbox_area(box), locked_area) / max(_bbox_area(box), locked_area)
        score += ratio * 0.14

    locked_aspect = target_lock.get("aspect")
    if locked_aspect:
        aspect = float(box["w"] / max(1, box["h"]))
        ratio = min(aspect, locked_aspect) / max(aspect, locked_aspect)
        score += ratio * 0.08

    if frame is not None and target_lock.get("hist") is not None:
        score += _appearance_similarity(frame, box) * 0.20

    if not tap_point and not locked_bbox and not locked_center:
        frame_center = {"x": frame_w // 2, "y": frame_h // 2}
        max_dist = max(1.0, (frame_w ** 2 + frame_h ** 2) ** 0.5)
        dist = (_distance_sq(center, frame_center) ** 0.5) / max_dist
        score += (_bbox_area(box) / max(1, frame_w * frame_h)) * 0.30
        score += (1.0 - min(1.0, dist)) * 0.20

    return score


def _pick_target_bbox(boxes, tap_point=None, reference_center=None, frame=None):
    if not boxes:
        return None

    return max(
        boxes,
        key=lambda box: _candidate_lock_score(box, frame=frame, tap_point=tap_point, reference_center=reference_center),
    )


def _pick_locked_target_bbox(boxes, frame=None):
    if not boxes:
        return None
    ranked = sorted(boxes, key=lambda box: _target_match_confidence(box, frame=frame), reverse=True)
    best = ranked[0]
    if _is_same_locked_target(best, frame=frame, strict=True):
        best = dict(best)
        best["identity_confidence"] = _target_match_confidence(best, frame=frame)
        return best
    return None


def _tap_matches_bbox(tap_point, bbox, margin=0.06):
    if not tap_point or not bbox:
        return False
    frame_w = robot_state.get("frame_size", {}).get("width", 320)
    frame_h = robot_state.get("frame_size", {}).get("height", 240)
    pad_x = max(6, int(frame_w * margin))
    pad_y = max(6, int(frame_h * margin))
    return (
        tap_point["x"] >= bbox["x"] - pad_x
        and tap_point["x"] <= bbox["x"] + bbox["w"] + pad_x
        and tap_point["y"] >= bbox["y"] - pad_y
        and tap_point["y"] <= bbox["y"] + bbox["h"] + pad_y
    )


def _detect_person(frame):
    pose_people = _detect_pose_people(frame)
    if pose_people:
        return _pick_target_bbox(pose_people, frame=frame)
    return _pick_target_bbox(_detect_people(frame), frame=frame)


def _detect_follow_people(frame):
    pose_people = _detect_pose_people(frame)
    if pose_people:
        _set_state(tracker_backend="yolo_pose_identity")
        return pose_people
    people = _detect_people(frame)
    if people:
        _set_state(tracker_backend="yolo_identity")
    return people


def _pose_center_from_keypoints(keypoints):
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


def _pose_bbox_from_keypoints(keypoints, frame_w, frame_h):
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
    x1, y1 = int(min(xs)), int(min(ys))
    x2, y2 = int(max(xs)), int(max(ys))
    pad_x = int(max(8, (x2 - x1) * 0.18))
    pad_y = int(max(8, (y2 - y1) * 0.12))
    x, y, w, h = _clip_bbox(x1 - pad_x, y1 - pad_y, (x2 - x1) + pad_x * 2, (y2 - y1) + pad_y * 2, frame_w, frame_h)
    return {
        "x": x,
        "y": y,
        "w": w,
        "h": h,
        "pose_height_ratio": round((max(1.0, y2 - y1) / max(1.0, frame_h)), 3),
    }


def _detect_pose_people(frame):
    if REMOTE_VISION_ENABLED:
        remote_people = _remote_detect_people(frame, mode="pose")
        if remote_people is not None:
            if remote_people or not LOCAL_VISION_ENABLED:
                return remote_people

    if pose_model is None:
        return []
    frame_h, frame_w = frame.shape[:2]
    people = []
    try:
        results = pose_model(frame, verbose=False, imgsz=320)
    except Exception:
        return []
    for result in results:
        boxes = getattr(result, "boxes", None)
        keypoints_obj = getattr(result, "keypoints", None)
        if boxes is None or keypoints_obj is None or keypoints_obj.data is None:
            continue
        keypoints_data = keypoints_obj.data.cpu().numpy()
        for idx, box in enumerate(boxes):
            conf = float(box.conf[0].item()) if getattr(box, "conf", None) is not None else 0.5
            if conf < 0.35 or idx >= len(keypoints_data):
                continue
            pose_center = _pose_center_from_keypoints(keypoints_data[idx])
            pose_bbox = _pose_bbox_from_keypoints(keypoints_data[idx], frame_w, frame_h)
            if not pose_center or not pose_bbox:
                continue
            pose_bbox["score"] = conf
            pose_bbox["pose_center"] = {
                "x": pose_center["x"],
                "y": pose_center["y"],
            }
            pose_bbox["pose_confidence"] = pose_center["confidence"]
            people.append(pose_bbox)
    if people:
        _set_state(detector_backend="pose")
    return people


def _create_tracker():
    if cv2 is None:
        return None, None
    try:
        if hasattr(cv2, "TrackerCSRT_create"):
            return cv2.TrackerCSRT_create(), "csrt"
        if hasattr(cv2, "legacy") and hasattr(cv2.legacy, "TrackerCSRT_create"):
            return cv2.legacy.TrackerCSRT_create(), "csrt"
    except Exception:
        pass
    try:
        if hasattr(cv2, "TrackerKCF_create"):
            return cv2.TrackerKCF_create(), "kcf"
        if hasattr(cv2, "legacy") and hasattr(cv2.legacy, "TrackerKCF_create"):
            return cv2.legacy.TrackerKCF_create(), "kcf"
    except Exception:
        pass
    return None, None


tracker = None


def _start_bbox_tracker(frame, bbox):
    global tracker
    tracker, backend = _create_tracker()
    if tracker is None:
        centroid_track["bbox"] = dict(bbox)
        centroid_track["last_seen"] = time.time()
        _set_state(tracker_active=True, tracker_backend="centroid")
        return True
    try:
        tracker.init(frame, (bbox["x"], bbox["y"], bbox["w"], bbox["h"]))
        _set_state(tracker_active=True, tracker_backend=backend)
        return True
    except Exception:
        tracker = None
        centroid_track["bbox"] = dict(bbox)
        centroid_track["last_seen"] = time.time()
        _set_state(tracker_active=True, tracker_backend="centroid")
        return True


def _update_tracker(frame):
    global tracker
    snap = _snapshot_state()
    if snap.get("tracker_backend") == "centroid":
        bbox = centroid_track.get("bbox")
        if bbox and (time.time() - centroid_track.get("last_seen", 0.0)) < 0.5:
            return dict(bbox)
        _set_state(tracker_active=False)
        return None
    if tracker is None:
        return None
    try:
        ok, tracked = tracker.update(frame)
        if not ok:
            _set_state(tracker_active=False)
            return None
        x, y, w, h = [int(v) for v in tracked]
        return {"x": x, "y": y, "w": w, "h": h}
    except Exception:
        _set_state(tracker_active=False)
        return None


def _sample_manual_color(frame, px, py):
    if cv2 is None or np is None:
        return None

    frame_h, frame_w = frame.shape[:2]
    x = max(0, min(int(px), frame_w - 1))
    y = max(0, min(int(py), frame_h - 1))
    radius = 12
    x1 = max(0, x - radius)
    y1 = max(0, y - radius)
    x2 = min(frame_w, x + radius)
    y2 = min(frame_h, y + radius)

    roi = frame[y1:y2, x1:x2]
    if roi.size == 0:
        return None

    hsv_roi = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
    median = np.median(hsv_roi.reshape(-1, 3), axis=0)
    hue, sat, val = [int(v) for v in median]

    return {
        "h": hue,
        "s": sat,
        "v": val,
        "h_tol": 12,
        "s_tol": 70,
        "v_tol": 70,
    }


def _find_color_target(frame, hsv_cfg):
    if cv2 is None or np is None or not hsv_cfg:
        return None

    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    h = hsv_cfg["h"]
    s = hsv_cfg["s"]
    v = hsv_cfg["v"]
    h_tol = hsv_cfg.get("h_tol", 12)
    s_tol = hsv_cfg.get("s_tol", 70)
    v_tol = hsv_cfg.get("v_tol", 70)

    lower = np.array([max(0, h - h_tol), max(40, s - s_tol), max(40, v - v_tol)], dtype=np.uint8)
    upper = np.array([min(179, h + h_tol), min(255, s + s_tol), min(255, v + v_tol)], dtype=np.uint8)
    mask = cv2.inRange(hsv, lower, upper)

    kernel = np.ones((5, 5), np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)

    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None

    contour = max(contours, key=cv2.contourArea)
    area = cv2.contourArea(contour)
    if area < 1200:
        return None

    x, y, w, h = cv2.boundingRect(contour)
    return {"x": int(x), "y": int(y), "w": int(w), "h": int(h), "mask": mask}


def _drive_follow(frame_w, frame_h, bbox):
    pose_center = bbox.get("pose_center")
    if pose_center:
        measured_center_x = pose_center["x"]
        center_y = pose_center["y"]
    else:
        measured_center_x = bbox["x"] + bbox["w"] / 2
        center_y = bbox["y"] + bbox["h"] / 2
    previous_center_x = follow_control.get("smoothed_center_x")
    center_x = measured_center_x if previous_center_x is None else ((previous_center_x * 0.65) + (measured_center_x * 0.35))
    follow_control["smoothed_center_x"] = center_x
    frame_center_x = frame_w / 2
    frame_center_y = frame_h / 2
    error = center_x - frame_center_x
    error_y = center_y - frame_center_y
    norm_x = float(error / max(1.0, frame_center_x))
    norm_y = float(error_y / max(1.0, frame_center_y))
    height_ratio = float(bbox.get("pose_height_ratio") or (bbox["h"] / max(1.0, frame_h)))
    previous_ratio = follow_control.get("smoothed_height_ratio")
    smoothed_ratio = height_ratio if previous_ratio is None else ((previous_ratio * 0.55) + (height_ratio * 0.45))
    follow_control["smoothed_height_ratio"] = smoothed_ratio

    stop_height_ratio = max(0.20, min(0.98, FOLLOW_STOP_HEIGHT_RATIO))
    slow_height_ratio = max(0.15, min(stop_height_ratio, FOLLOW_SLOW_HEIGHT_RATIO))
    steer_deadband = max(0.04, min(0.45, FOLLOW_STEER_DEADBAND))
    hard_steer = max(steer_deadband, min(0.75, FOLLOW_HARD_STEER))
    abs_x = abs(norm_x)

    distance_gap = max(0.0, stop_height_ratio - smoothed_ratio)
    forward_speed = 34 + min(34, (distance_gap / max(0.01, stop_height_ratio)) * 60)
    if smoothed_ratio >= slow_height_ratio:
        forward_speed = min(forward_speed, 36)
    turn_speed = 34 + min(28, abs_x * 48)
    command = "stop"
    distance_state = "tracking"

    if smoothed_ratio >= stop_height_ratio:
        command = "stop"
        distance_state = "reached"
    elif abs_x > hard_steer:
        command = "left" if norm_x < 0 else "right"
        distance_state = "aligning"
    elif abs_x > steer_deadband:
        command = "left" if norm_x < 0 else "right"
        turn_speed = min(turn_speed, 42)
        distance_state = "aligning"
    else:
        command = "forward"
        distance_state = "forward"

    now = time.time()
    last_command = follow_control.get("last_command", "stop")
    if command != last_command and now - float(follow_control.get("last_command_ts", 0.0)) < 0.18:
        command = last_command
    else:
        follow_control["last_command"] = command
        follow_control["last_command_ts"] = now

    _set_state(
        center_error={"x": round(norm_x, 3), "y": round(norm_y, 3)},
        distance_ratio=round(smoothed_ratio, 3),
        distance_state=distance_state,
        pose_center=dict(pose_center) if pose_center else None,
        pose_confidence=round(float(bbox.get("pose_confidence", 0.0)), 3) if pose_center else 0.0,
    )

    if _lidar_blocked():
        stop_all()
        _set_state(distance_state="blocked", obstacle_state="blocked", status="Obstacle detected - stopped")
        speak_once("follow_hold", "Obstacle detected. Holding position.", cooldown=4.0)
        return

    if command == "left":
        left(turn_speed)
        speak_once("move_left_hint", "Target is moving left.", cooldown=4.0)
    elif command == "right":
        right(turn_speed)
        speak_once("move_right_hint", "Target is moving right.", cooldown=4.0)
    elif command == "forward":
        forward(forward_speed)
        speak_once("follow_forward", "Following target.", cooldown=5.0)
    else:
        stop_all()
        speak_once("follow_hold", "Target is at a safe distance. Holding position.", cooldown=5.0)


def _draw_overlay(frame, snap):
    if cv2 is None:
        return frame

    status = snap.get("status", "Ready")
    frame_h, frame_w = frame.shape[:2]
    fps = float(snap.get("fps", 0.0) or 0.0)
    command = str(snap.get("motor_command", "stop")).upper()
    mode = str(snap.get("detection_mode", "idle")).upper()
    lock_conf = float(snap.get("lock_confidence", 0.0) or 0.0)
    center_error = snap.get("center_error") or {"x": 0.0, "y": 0.0}
    distance_state = str(snap.get("distance_state", "unknown")).upper()
    distance_ratio = float(snap.get("distance_ratio", 0.0) or 0.0)
    pose_center = snap.get("pose_center")
    pose_conf = float(snap.get("pose_confidence", 0.0) or 0.0)

    cv2.rectangle(frame, (0, 0), (frame_w, 26), (0, 0, 0), -1)
    cv2.rectangle(frame, (0, frame_h - 26), (frame_w, frame_h), (0, 0, 0), -1)
    cv2.putText(frame, f"FPS: {fps:.1f}", (6, 19), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (230, 210, 255), 2)
    cv2.putText(frame, f"Mode: {mode}", (94, 19), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (255, 255, 255), 1)
    cv2.putText(frame, f"Lock: {lock_conf * 100:.0f}%", (182, 19), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (255, 255, 255), 1)
    cv2.putText(frame, f"D:{distance_ratio:.2f}", (248, 19), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (255, 255, 255), 1)
    cv2.putText(frame, "Tracking" if snap.get("target_locked") else "Searching", (frame_w - 92, 19), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (80, 255, 80), 2)

    cx = frame_w // 2
    cy = frame_h // 2
    cv2.line(frame, (cx, 26), (cx, frame_h - 26), (255, 90, 60), 2)
    cv2.line(frame, (0, cy), (frame_w, cy), (255, 90, 60), 2)
    tolerance = int(frame_w * 0.14)
    cv2.line(frame, (cx - tolerance, 26), (cx - tolerance, frame_h - 26), (100, 255, 70), 2)
    cv2.line(frame, (cx + tolerance, 26), (cx + tolerance, frame_h - 26), (100, 255, 70), 2)

    bbox = snap.get("last_bbox")
    if bbox:
        x, y, w, h = bbox["x"], bbox["y"], bbox["w"], bbox["h"]
        color = (80, 255, 120)
        guide_color = (70, 200, 255)
        cv2.rectangle(frame, (x, y), (x + w, y + h), color, 2)
        cv2.rectangle(frame, (max(0, x - 10), max(26, y - 10)), (min(frame_w - 1, x + w + 10), min(frame_h - 27, y + h + 10)), guide_color, 1)
        label = f"{lock_conf * 100:.0f}% {snap.get('target_source', 'target')}"
        cv2.putText(frame, label, (x, max(24, y - 8)), cv2.FONT_HERSHEY_SIMPLEX, 0.55, color, 2)
        target_cx = x + w // 2
        target_cy = y + h // 2
        cv2.circle(frame, (target_cx, target_cy), 4, color, -1)
        if pose_center:
            px, py = int(pose_center["x"]), int(pose_center["y"])
            cv2.circle(frame, (px, py), 6, (0, 80, 255), -1)
            cv2.putText(frame, f"POSE {pose_conf * 100:.0f}%", (px + 8, max(34, py - 8)), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (0, 150, 255), 1)
    else:
        cv2.putText(frame, "Tap a person to select the follow target", (12, 76), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (180, 180, 180), 1)

    cv2.putText(frame, f"X: {center_error.get('x', 0.0):+.3f}", (58, frame_h - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (120, 255, 80), 1)
    cv2.putText(frame, f"Y: {center_error.get('y', 0.0):+.3f}", (132, frame_h - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (80, 120, 255), 1)
    cv2.putText(frame, command, (frame_w // 2 - 24, frame_h - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (255, 255, 80), 2)
    cv2.putText(frame, f"Speed: {float(snap.get('speed_percent', 0.0) or 0.0):.1f}%", (frame_w - 98, frame_h - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (220, 210, 255), 1)
    if status:
        cv2.putText(frame, f"{distance_state} | {status}"[:48], (6, frame_h - 31), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1)

    return frame


def _process_frame(frame):
    snap = _snapshot_state()
    frame_h, frame_w = frame.shape[:2]
    bbox = None
    confidence = 0.0
    status = snap["status"]
    target_source = snap["target_source"]
    last_center = None
    frame_counter = int(snap.get("frame_counter", 0)) + 1
    now = time.time()
    previous_frame_ts = float(snap.get("last_frame_ts", 0.0) or 0.0)
    fps = (1.0 / max(0.001, now - previous_frame_ts)) if previous_frame_ts else 0.0
    _set_state(frame_counter=frame_counter, frame_size={"width": frame_w, "height": frame_h}, fps=round(fps, 1), last_frame_ts=now)

    if snap["detection_mode"] == "color" and snap["manual_hsv"]:
        found = _find_color_target(frame, snap["manual_hsv"])
        if found:
            bbox = {k: found[k] for k in ("x", "y", "w", "h")}
            confidence = 1.0
            target_source = "manual_color"
            status = "Manual color lock active"
    elif snap["detection_mode"] in ("person", "center"):
        boxes = _detect_follow_people(frame)
        if target_lock.get("bbox") is not None:
            bbox = _pick_locked_target_bbox(boxes, frame=frame)
        else:
            reference_center = {"x": frame_w // 2, "y": frame_h // 2} if snap["detection_mode"] == "center" else snap.get("last_center")
            bbox = _pick_target_bbox(boxes, reference_center=reference_center, frame=frame)

        if bbox:
            confidence = bbox.get("identity_confidence") or _candidate_lock_score(bbox, frame=frame, reference_center=snap.get("last_center"))
            confidence = min(1.0, max(float(bbox.get("score", 0.4)), confidence))
            target_source = snap.get("target_source") or "selected_person"
            status = "YOLO pose target updated" if bbox.get("pose_center") else "YOLO target updated"
            centroid_track["bbox"] = dict(bbox)
            centroid_track["last_seen"] = time.time()
            _set_state(tracker_active=False)
        else:
            fallback = _update_tracker(frame) if snap.get("tracker_active") else None
            if fallback and _is_same_locked_target(fallback, frame=frame, strict=False):
                bbox = fallback
                confidence = max(0.35, _target_match_confidence(bbox, frame=frame) * 0.82)
                target_source = snap.get("target_source") or "selected_person"
                status = f"Brief tracker fallback ({snap.get('tracker_backend', 'tracker')})"
            else:
                _set_state(tracker_active=False)

    if bbox:
        last_center = {"x": int(bbox["x"] + bbox["w"] / 2), "y": int(bbox["y"] + bbox["h"] / 2)}
        pose_center = bbox.get("pose_center")
        pose_confidence = bbox.get("pose_confidence")
        bbox = {k: int(bbox[k]) for k in ("x", "y", "w", "h")}
        if pose_center:
            bbox["pose_center"] = pose_center
        if pose_confidence:
            bbox["pose_confidence"] = pose_confidence
        _update_target_lock(frame, bbox, confidence=confidence)
        _set_state(
            last_bbox=bbox,
            last_center=last_center,
            target_locked=True,
            target_source=target_source,
            last_seen_ts=time.time(),
            frame_size={"width": frame_w, "height": frame_h},
            status=status,
        )
        centroid_track["bbox"] = dict(bbox)
        centroid_track["last_seen"] = time.time()

        if snap["follow_enabled"]:
            _drive_follow(frame_w, frame_h, bbox)
            _set_state(status=f"Following {target_source.replace('_', ' ')}")
        else:
            stop_all()
            _set_state(status="Target locked - press Follow to move", distance_state="ready")
    else:
        lost_frames = int(snap.get("lost_frames", 0)) + 1
        locked_recently = (
            target_lock.get("bbox") is not None
            and (time.time() - float(target_lock.get("updated_at", 0.0))) < float(snap.get("lock_grace_seconds", 2.5))
        )
        _set_state(lost_frames=lost_frames)
        if snap["follow_enabled"]:
            stop_all()
            if locked_recently:
                _set_state(
                    status="Target briefly lost - holding lock",
                    tracker_active=False,
                    target_locked=True,
                    lock_confidence=max(0.0, float(snap.get("lock_confidence", 0.0)) * 0.75),
                )
            else:
                centroid_track["bbox"] = None
                _set_state(
                    status="Target lost - stopped",
                    tracker_active=False,
                    target_locked=False,
                    lock_confidence=0.0,
                )
                speak_once("target_lost", "The system is out of focus. Please come in front of the camera.", cooldown=5.0)
                speak_once("move_aside", cooldown=5.0)
        else:
            _set_state(status="Searching for target", target_locked=locked_recently)

    return _draw_overlay(frame, _snapshot_state())


def generate():
    if cv2 is None or np is None:
        error_img = b'<svg width="320" height="240" xmlns="http://www.w3.org/2000/svg"><rect width="100%" height="100%" fill="black"/><text x="20" y="120" fill="orange" font-family="Arial" font-size="18">OpenCV unavailable</text></svg>'
        while True:
            yield (b'--frame\r\nContent-Type: image/svg+xml\r\n\r\n' + error_img + b'\r\n')
            time.sleep(1)

    while True:
        try:
            if not _snapshot_state()["camera_on"] and not _open_camera():
                frame = _blank_frame(_snapshot_state()["status"])
                ret, buffer = cv2.imencode(".jpg", frame)
                if ret:
                    yield (b'--frame\r\nContent-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n')
                time.sleep(0.8)
                continue

            if cap is None or not cap.isOpened():
                frame = _blank_frame("Camera unavailable")
                ret, buffer = cv2.imencode(".jpg", frame)
                if ret:
                    yield (b'--frame\r\nContent-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n')
                time.sleep(0.8)
                continue

            ret, frame = cap.read()
            if not ret:
                time.sleep(0.05)
                continue

            frame = cv2.resize(frame, (320, 240))
            processed = _process_frame(frame)

            ret, buffer = cv2.imencode(".jpg", processed)
            if not ret:
                continue

            yield (
                b"--frame\r\n"
                b"Content-Type: image/jpeg\r\n\r\n" +
                buffer.tobytes() + b"\r\n"
            )
        except Exception:
            time.sleep(0.2)


init_camera()


@robot_bp.route("/video")
def video():
    return Response(generate(), mimetype="multipart/x-mixed-replace; boundary=frame")


@robot_bp.route("/status")
def status():
    return jsonify(_snapshot_state())


@robot_bp.route("/lidar", methods=["POST"])
def lidar_update():
    data = request.get_json(silent=True) or {}
    front_m = data.get("front_m")
    min_m = data.get("min_m")

    try:
        front_m = float(front_m) if front_m is not None else None
        min_m = float(min_m) if min_m is not None else None
    except (TypeError, ValueError):
        return jsonify({"status": "error", "message": "front_m/min_m must be numbers"}), 400

    obstacle_state = "clear"
    safety_distance = front_m if front_m is not None and front_m > 0.0 else min_m
    if safety_distance is not None and safety_distance > 0.0 and safety_distance <= LIDAR_STOP_DISTANCE_M:
        obstacle_state = "blocked"
        stop_all()

    _set_state(
        lidar_front_m=front_m,
        lidar_min_m=min_m,
        lidar_last_ts=time.time(),
        obstacle_state=obstacle_state,
    )
    return jsonify({"status": "ok", "state": _snapshot_state()})


@robot_bp.route("/camera/start", methods=["POST", "GET"])
def start_camera():
    lang = request.values.get("lang", "en")
    set_language(lang)
    ok = _open_camera()
    if ok:
        speak_once("camera_on", cooldown=2.0, lang=lang)
    snap = _snapshot_state()
    return jsonify({"status": "ok" if ok else "error", "state": snap, "camera_index": camera_index})


@robot_bp.route("/camera/stop", methods=["POST", "GET"])
def stop_camera():
    lang = request.values.get("lang", "en")
    set_language(lang)
    _close_camera()
    speak_once("camera_off", cooldown=2.0, lang=lang)
    return jsonify({"status": "ok", "state": _snapshot_state()})


@robot_bp.route("/manual_lock", methods=["POST"])
def manual_lock():
    if cv2 is None:
        return jsonify({"status": "error", "message": "OpenCV not available"}), 500

    data = request.get_json(silent=True) or {}
    norm_x = float(data.get("x", 0.5))
    norm_y = float(data.get("y", 0.5))
    mode = data.get("mode", "csrt")
    lang = data.get("lang", "en")
    set_language(lang)

    if not _open_camera() or cap is None:
        return jsonify({"status": "error", "message": "Camera unavailable"}), 503

    ret, frame = cap.read()
    if not ret:
        return jsonify({"status": "error", "message": "Failed to capture frame"}), 500

    frame = cv2.resize(frame, (320, 240))
    px = int(max(0.0, min(1.0, norm_x)) * (frame.shape[1] - 1))
    py = int(max(0.0, min(1.0, norm_y)) * (frame.shape[0] - 1))
    tap_point = {"x": px, "y": py}

    if mode == "color":
        hsv_cfg = _sample_manual_color(frame, px, py)
        if not hsv_cfg:
            return jsonify({"status": "error", "message": "Could not sample color lock", "state": _snapshot_state()}), 400
        found = _find_color_target(frame, hsv_cfg)
        if not found:
            return jsonify({"status": "error", "message": "Color target not visible enough", "state": _snapshot_state()}), 404
        bbox = {k: int(found[k]) for k in ("x", "y", "w", "h")}
        _update_target_lock(frame, bbox, confidence=1.0)
        _set_state(
            camera_on=True,
            detection_mode="color",
            target_locked=True,
            target_source="manual_color",
            manual_hsv=hsv_cfg,
            tracker_active=False,
            last_bbox=bbox,
            last_center=_bbox_center(bbox),
            status="Color lock acquired",
        )
        speak_once("manual_lock_ok", cooldown=2.0, lang=lang)
        return jsonify({"status": "ok", "message": "Color lock acquired", "state": _snapshot_state()})

    people = _detect_pose_people(frame) or _detect_people(frame)
    people = [box for box in people if _tap_matches_bbox(tap_point, box)]
    bbox = _pick_target_bbox(people, tap_point=tap_point, frame=frame)
    if not bbox:
        _set_state(
            camera_on=True,
            detection_mode="person",
            target_locked=False,
            target_source="none",
            tracker_active=False,
            last_bbox=None,
            last_center=None,
            status="Tap directly on the person to lock",
        )
        speak_once("no_person_detected", cooldown=4.0, lang=lang)
        return jsonify({"status": "error", "message": "Tap directly on the person you want to follow", "state": _snapshot_state()}), 404

    pose_center = bbox.get("pose_center")
    pose_confidence = bbox.get("pose_confidence")
    bbox = {k: int(bbox[k]) for k in ("x", "y", "w", "h")}
    if pose_center:
        bbox["pose_center"] = pose_center
    if pose_confidence:
        bbox["pose_confidence"] = pose_confidence
    center = _bbox_center(bbox)
    _update_target_lock(frame, bbox, confidence=max(0.75, float(bbox.get("score", 0.75))))
    status_msg = "Selected person identity lock acquired"
    _set_state(
        camera_on=True,
        detection_mode="person",
        target_locked=True,
        target_source="manual_csrt",
        manual_hsv=None,
        tracker_active=False,
        tracker_backend="yolo_pose_identity",
        last_bbox=bbox,
        last_center=center,
        status=status_msg,
    )
    speak_once("person_lock", cooldown=2.0, lang=lang)
    return jsonify({"status": "ok", "message": status_msg, "state": _snapshot_state()})


@robot_bp.route("/center_lock", methods=["POST"])
def center_lock():
    data = request.get_json(silent=True) or {}
    lang = data.get("lang", "en")
    set_language(lang)
    if not REMOTE_VISION_ENABLED and person_detector is None and yolo_model is None:
        return jsonify({"status": "error", "message": "Person detector unavailable"}), 500
    if not _open_camera() or cap is None:
        return jsonify({"status": "error", "message": "Camera unavailable"}), 503

    ret, frame = cap.read()
    if not ret:
        return jsonify({"status": "error", "message": "Failed to capture frame"}), 500

    frame = cv2.resize(frame, (320, 240))
    frame_h, frame_w = frame.shape[:2]
    frame_center = {"x": frame_w // 2, "y": frame_h // 2}
    bbox = _pick_target_bbox(_detect_pose_people(frame) or _detect_people(frame), reference_center=frame_center, frame=frame)
    if not bbox:
        _set_state(camera_on=True, detection_mode="center", target_locked=False, target_source="none", last_bbox=None, tracker_active=False, status="No centered person detected")
        speak_once("no_person_detected", cooldown=4.0, lang=lang)
        return jsonify({"status": "error", "message": "No centered person detected", "state": _snapshot_state()}), 404

    pose_center = bbox.get("pose_center")
    pose_confidence = bbox.get("pose_confidence")
    bbox = {k: int(bbox[k]) for k in ("x", "y", "w", "h")}
    if pose_center:
        bbox["pose_center"] = pose_center
    if pose_confidence:
        bbox["pose_confidence"] = pose_confidence
    _update_target_lock(frame, bbox, confidence=max(0.75, float(bbox.get("score", 0.75))))
    _set_state(
        camera_on=True,
        detection_mode="center",
        target_locked=True,
        target_source="center_person",
        manual_hsv=None,
        tracker_active=False,
        tracker_backend="yolo_pose_identity",
        last_bbox=bbox,
        last_center=_bbox_center(bbox),
        status="Center-position person lock acquired",
    )
    speak_once("person_lock", cooldown=2.0, lang=lang)
    return jsonify({"status": "ok", "message": "Center-position person lock acquired", "state": _snapshot_state()})


@robot_bp.route("/detect_person", methods=["POST"])
def detect_person():
    data = request.get_json(silent=True) or {}
    lang = data.get("lang", "en")
    set_language(lang)
    if not REMOTE_VISION_ENABLED and person_detector is None and yolo_model is None:
        return jsonify({"status": "error", "message": "Person detector unavailable"}), 500
    if not _open_camera() or cap is None:
        return jsonify({"status": "error", "message": "Camera unavailable"}), 503

    ret, frame = cap.read()
    if not ret:
        return jsonify({"status": "error", "message": "Failed to capture frame"}), 500

    frame = cv2.resize(frame, (320, 240))
    bbox = _detect_person(frame)
    if not bbox:
        _set_state(camera_on=True, detection_mode="person", target_locked=False, target_source="none", last_bbox=None, tracker_active=False, status="No person detected")
        speak_once("no_person_detected", cooldown=4.0, lang=lang)
        return jsonify({"status": "error", "message": "No person detected", "state": _snapshot_state()}), 404

    bbox = {k: int(bbox[k]) for k in ("x", "y", "w", "h")}
    _update_target_lock(frame, bbox, confidence=max(0.75, float(bbox.get("score", 0.75))))

    _set_state(
        camera_on=True,
        detection_mode="person",
        target_locked=True,
        target_source="selected_person",
        tracker_active=False,
        tracker_backend="yolo_pose_identity",
        last_bbox=bbox,
        last_center=_bbox_center(bbox),
        status="Selected person lock acquired",
        follow_enabled=True,
    )
    speak_once("ready_to_follow", "The system ready to follow you.", cooldown=2.0, lang=lang)
    return jsonify({"status": "ok", "message": "Selected person lock acquired", "state": _snapshot_state()})


@robot_bp.route("/unlock", methods=["POST"])
def unlock():
    stop_all()
    _set_state(
        follow_enabled=False,
        detection_mode="idle",
        target_locked=False,
        target_source="none",
        manual_hsv=None,
        tracker_active=False,
        tracker_backend="centroid",
        last_bbox=None,
        last_center=None,
        status="Lock cleared",
        center_error={"x": 0.0, "y": 0.0},
        distance_ratio=0.0,
        distance_state="unknown",
    )
    centroid_track["bbox"] = None
    _reset_follow_control()
    _clear_target_lock()
    speak_once("lock_cleared", cooldown=2.0)
    return jsonify({"status": "ok", "state": _snapshot_state()})


@robot_bp.route("/start_follow", methods=["POST", "GET"])
def start_follow():
    lang = request.values.get("lang", "en")
    set_language(lang)
    snap = _snapshot_state()
    if not snap["camera_on"]:
        _open_camera()
        snap = _snapshot_state()
    if not snap["target_locked"]:
        return jsonify({"status": "error", "message": "Lock a target first"}), 400

    _set_state(follow_enabled=True, status="Follow mode active")
    speak_once("follow_started", cooldown=2.0, lang=lang)
    return jsonify({"status": "ok", "message": "Follow started", "state": _snapshot_state()})


@robot_bp.route("/stop_follow", methods=["POST", "GET"])
def stop_follow_route():
    lang = request.values.get("lang", "en")
    set_language(lang)
    stop_all()
    _reset_follow_control()
    _set_state(follow_enabled=False, status="Follow mode stopped", distance_state="unknown")
    speak_once("follow_stopped", cooldown=2.0, lang=lang)
    return jsonify({"status": "ok", "message": "Follow stopped", "state": _snapshot_state()})


@robot_bp.route("/forward")
def r_forward():
    forward()
    return jsonify({"status": "Forward", "state": _snapshot_state()})


@robot_bp.route("/left")
def r_left():
    left()
    return jsonify({"status": "Left", "state": _snapshot_state()})


@robot_bp.route("/right")
def r_right():
    right()
    return jsonify({"status": "Right", "state": _snapshot_state()})


@robot_bp.route("/stop")
def r_stop():
    stop_all()
    return jsonify({"status": "Stop", "state": _snapshot_state()})
