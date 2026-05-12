import json
import math
import os
import struct
import time
from urllib import request as urlrequest

import serial


PORT = os.environ.get("SMART_TROLLEY_LIDAR_PORT", "/dev/ttyUSB0")
BAUDRATE = int(os.environ.get("SMART_TROLLEY_LIDAR_BAUDRATE", "128000"))
ROBOT_URL = os.environ.get("SMART_TROLLEY_ROBOT_URL", "http://127.0.0.1:5001").rstrip("/")
FRONT_DEGREES = float(os.environ.get("SMART_TROLLEY_LIDAR_FRONT_DEGREES", "45"))
RANGE_MIN_M = float(os.environ.get("SMART_TROLLEY_LIDAR_RANGE_MIN_M", "0.10"))
RANGE_MAX_M = float(os.environ.get("SMART_TROLLEY_LIDAR_RANGE_MAX_M", "12.0"))
POST_HZ = float(os.environ.get("SMART_TROLLEY_LIDAR_POST_HZ", "7.0"))
SUPPORT_MOTOR_DTR = os.environ.get("SMART_TROLLEY_LIDAR_SUPPORT_MOTOR_DTR", "1") != "0"
MOTOR_DTR_ACTIVE = os.environ.get("SMART_TROLLEY_LIDAR_MOTOR_DTR_ACTIVE", "0") != "0"

START_SCAN = b"\xA5\x60"
STOP_SCAN = b"\xA5\x65"
PACKET_HEADERS = (b"\x55\xAA", b"\xAA\x55")


def _angle_from_raw(raw):
    return ((raw >> 1) / 64.0) % 360.0


def _distance_from_sample(raw):
    return (raw >> 2) / 1000.0


def _angle_in_front(angle_deg):
    angle = ((angle_deg + 180.0) % 360.0) - 180.0
    return abs(angle) <= (FRONT_DEGREES / 2.0)


def _post(front_m, min_m):
    payload = {
        "front_m": round(front_m, 3) if front_m is not None else None,
        "min_m": round(min_m, 3) if min_m is not None else None,
    }
    data = json.dumps(payload).encode("utf-8")
    req = urlrequest.Request(
        ROBOT_URL + "/robot/lidar",
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        urlrequest.urlopen(req, timeout=0.25).read()
        return True
    except Exception as exc:
        print(f"LiDAR post failed: {exc}")
        return False


def _read_exact(ser, size):
    data = ser.read(size)
    return data if len(data) == size else None


def _sync_packet(ser):
    previous = b""
    while True:
        byte = ser.read(1)
        if not byte:
            return False
        if previous + byte in PACKET_HEADERS:
            return True
        previous = byte


def _read_packet(ser):
    if not _sync_packet(ser):
        return []

    meta = _read_exact(ser, 8)
    if not meta:
        return []

    ct, sample_count, first_raw, last_raw, checksum = struct.unpack("<BBHHH", meta)
    if sample_count <= 0 or sample_count > 120:
        return []

    sample_bytes = _read_exact(ser, sample_count * 2)
    if not sample_bytes:
        return []

    first_angle = _angle_from_raw(first_raw)
    last_angle = _angle_from_raw(last_raw)
    span = (last_angle - first_angle) % 360.0
    if span > 180.0 and sample_count > 1:
        span -= 360.0

    points = []
    for idx in range(sample_count):
        raw = struct.unpack_from("<H", sample_bytes, idx * 2)[0]
        distance = _distance_from_sample(raw)
        if not (RANGE_MIN_M <= distance <= RANGE_MAX_M):
            continue
        if sample_count == 1:
            angle = first_angle
        else:
            angle = (first_angle + (span * idx / (sample_count - 1))) % 360.0
        points.append((angle, distance))
    return points


def run():
    print(
        f"Starting direct YDLidar bridge on {PORT} @ {BAUDRATE}, "
        f"range {RANGE_MIN_M}-{RANGE_MAX_M} m, front +/-{FRONT_DEGREES / 2.0:.1f} deg"
    )
    min_interval = 1.0 / max(0.5, POST_HZ)
    last_post = 0.0
    front_window = []
    all_window = []

    while True:
        ser = None
        try:
            with serial.Serial(PORT, BAUDRATE, timeout=0.7) as ser:
                if SUPPORT_MOTOR_DTR:
                    ser.setDTR(MOTOR_DTR_ACTIVE)
                    time.sleep(0.3)
                ser.reset_input_buffer()
                ser.write(START_SCAN)
                ser.flush()
                print("YDLidar scan started")
                last_packet = time.time()

                while True:
                    points = _read_packet(ser)
                    if points:
                        last_packet = time.time()
                    elif time.time() - last_packet > 3.0:
                        print("No YDLidar scan packets yet; reconnecting")
                        break

                    for angle, distance in points:
                        all_window.append(distance)
                        if _angle_in_front(angle):
                            front_window.append(distance)

                    now = time.time()
                    if now - last_post >= min_interval:
                        min_m = min(all_window) if all_window else None
                        front_m = min(front_window) if front_window else None
                        if min_m is not None:
                            _post(front_m, min_m)
                            print(f"LiDAR front={front_m} min={min_m:.3f}")
                        front_window = []
                        all_window = []
                        last_post = now
        except KeyboardInterrupt:
            break
        except Exception as exc:
            print(f"LiDAR bridge error: {exc}. Reconnecting...")
            time.sleep(1.0)
        finally:
            try:
                if ser is not None and ser.is_open:
                    ser.write(STOP_SCAN)
                    ser.flush()
            except Exception:
                pass


if __name__ == "__main__":
    run()
