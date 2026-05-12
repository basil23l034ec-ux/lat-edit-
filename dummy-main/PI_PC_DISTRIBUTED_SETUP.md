# Smart Trolley Pi + PC Distributed Setup

This setup keeps the Raspberry Pi 5 as the hardware controller and moves heavy AI model processing to a PC.

## Hardware Roles

### Raspberry Pi 5

- USB webcam: captures trolley camera frames.
- PCA9685 over I2C: sends PWM signals.
- Two L298N motor drivers: drive the motors from PCA9685 control channels.
- YDLidar X4 Pro over USB: local obstacle safety.
- 7 inch HDMI LCD: opens the Smart UI kiosk/dashboard.
- Flask app: serves the Smart UI and `/robot/*` hardware API.

### PC

- Runs YOLO/pose inference using:
  - `yolov8n.pt`
  - `yolov8n-pose.pt`
- Receives camera frames from the Pi.
- Returns detected human boxes/pose center to the Pi.

The Pi still decides final motor safety and stops locally if LiDAR says an obstacle is too close.

## Network Layout

Put the Pi and PC on the same Wi-Fi/LAN.

Example:

- PC IP: `192.168.1.20`
- Pi IP: `192.168.1.35`
- PC vision server: `http://192.168.1.20:7000`
- Pi Smart UI: `http://192.168.1.35:5001`

## Simple Mental Model

Think of the system as two computers doing different jobs.

### PC Job

The PC is the AI brain.

- Runs heavy YOLO/pose models.
- Receives camera frames from the Pi.
- Detects the person.
- Sends only result data back to the Pi, like bounding box, pose center, and confidence.

### Pi Job

The Raspberry Pi is the trolley body.

- Opens the webcam.
- Shows the Smart UI on the 7 inch HDMI display.
- Talks to PCA9685 and L298N motor drivers.
- Reads YDLidar safety distance.
- Sends camera frames to the PC.
- Uses PC detection result to decide left, right, forward, or stop.
- Stops locally if obstacle is too close.

The PC does not directly drive the motor. That is important. The Pi should always keep final motor safety control.

## Current Code Changes

New files:

- `pc_vision_server.py`: PC-side YOLO inference server.
- `backend/remote_vision_client.py`: Pi-side HTTP client for sending frames to the PC.
- `hardware/lidar_http_bridge.py`: optional ROS2 `/scan` to `/robot/lidar` bridge.
- `run_pc_vision.sh`: starts the PC model server.
- `run_pi_remote.sh`: starts the Pi app in remote model mode.

Updated file:

- `backend/robot_api.py`

Important environment variables:

- `SMART_TROLLEY_VISION_MODE=remote`
- `SMART_TROLLEY_PC_VISION_URL=http://PC_IP:7000`
- `SMART_TROLLEY_REMOTE_TIMEOUT=1.5`
- `SMART_TROLLEY_LIDAR_STOP_M=0.45`

## Which Terminal Runs What

Use this exact terminal split when testing manually.

### PC Terminal 1: Start AI Vision Server

Run this on the PC, inside the project folder:

```bash
cd /path/to/dummy-main
./run_pc_vision.sh
```

Expected result:

```text
Loaded pose model: .../yolov8n-pose.pt
Loaded person model: .../yolov8n.pt
Running on http://127.0.0.1:7000
Running on http://PC_IP:7000
```

Keep this terminal open.

### Pi Terminal 1: Start Trolley App

Run this on the Raspberry Pi, inside the project folder:

```bash
cd /path/to/dummy-main
./run_pi_remote.sh PC_IP 7000
```

Example:

```bash
./run_pi_remote.sh 192.168.1.20 7000
```

Expected result:

```text
Robot API registered at /robot
SMART TROLLEY COMBINED FULL SYSTEM STARTED
Running on http://127.0.0.1:5001
Running on http://PI_IP:5001
```

Keep this terminal open.

### Pi Terminal 2: Start LiDAR Safety Bridge

Run this on the Raspberry Pi only after the YDLidar ROS2 driver is publishing `/scan`:

```bash
cd /path/to/dummy-main
export SMART_TROLLEY_ROBOT_URL=http://127.0.0.1:5001
python3 hardware/lidar_http_bridge.py
```

Keep this terminal open.

### Pi LCD Browser

Open this on the 7 inch HDMI display:

```text
http://127.0.0.1:5001/
```

For kiosk mode on Raspberry Pi OS:

```bash
chromium-browser --kiosk http://127.0.0.1:5001/
```

## PC Setup

From the project folder on the PC:

```bash
python3 -m venv venv
./venv/bin/pip install -r backend/requirements-pc-vision.txt
```

If the project already uses `.deps`, this also works:

```bash
./run_pc_vision.sh
```

Or explicitly:

```bash
export PYTHONPATH=.deps
export SMART_TROLLEY_MODEL_DIR="$(pwd)"
python3 pc_vision_server.py
```

The PC server runs on:

```text
http://0.0.0.0:7000
```

Test it:

```bash
curl http://127.0.0.1:7000/health
```

## Pi Setup

Install system packages:

```bash
sudo apt update
sudo apt install -y python3-pip python3-venv python3-opencv i2c-tools
```

Enable I2C:

```bash
sudo raspi-config
```

Then enable:

```text
Interface Options -> I2C -> Enable
```

Check PCA9685 is visible:

```bash
i2cdetect -y 1
```

Create a Pi venv that can see system OpenCV:

```bash
python3 -m venv --system-site-packages venv
./venv/bin/pip install --resume-retries 5 -r backend/requirements-pi-remote.txt
```

The Pi remote requirements intentionally do not install `ultralytics`, because the heavy model runs on the PC.

If you want to use the existing project dependency folder instead, keep using:

```bash
export PYTHONPATH=.deps
```

Start the Pi app in remote model mode:

```bash
./run_pi_remote.sh 192.168.1.20 7000
```

Replace `192.168.1.20` with your PC IP.

The Pi Smart UI runs on:

```text
http://PI_IP:5001
```

On the Pi LCD, open:

```text
http://127.0.0.1:5001/
```

## YDLidar X4 Pro Safety

Recommended flow:

1. Run the official YDLidar ROS2 driver on the Pi.
2. Confirm it publishes `sensor_msgs/LaserScan` on `/scan`.
3. Run the bridge:

```bash
export SMART_TROLLEY_ROBOT_URL=http://127.0.0.1:5001
python3 hardware/lidar_http_bridge.py
```

The bridge posts:

```text
POST /robot/lidar
```

with:

```json
{
  "front_m": 0.8,
  "min_m": 0.6
}
```

If `front_m` or `min_m` is below `SMART_TROLLEY_LIDAR_STOP_M`, default `0.45m`, the Pi immediately stops the motors.

## Data Flow

1. Pi webcam captures a frame.
2. Pi sends JPEG frame to PC:

```text
POST http://PC_IP:7000/infer
```

3. PC runs YOLO/pose and returns:

```json
{
  "status": "ok",
  "backend": "yolov8n-pose",
  "people": [
    {
      "x": 80,
      "y": 20,
      "w": 100,
      "h": 190,
      "score": 0.88,
      "pose_center": {"x": 130, "y": 105},
      "pose_confidence": 0.78
    }
  ]
}
```

4. Pi selects/locks the target.
5. Pi applies local safety rules.
6. Pi sends PWM output through PCA9685 to L298N motor drivers.

## Run Order

### Manual Smooth Flow

1. Power on the PC first.

2. On PC Terminal 1, start the AI server:

```bash
./run_pc_vision.sh
```

3. Check PC server health:

```bash
curl http://127.0.0.1:7000/health
```

4. Power on the Raspberry Pi.

5. On Pi Terminal 1, start the trolley app:

```bash
./run_pi_remote.sh PC_IP 7000
```

6. On Pi Terminal 2, start LiDAR bridge if ROS2 `/scan` is available:

```bash
python3 hardware/lidar_http_bridge.py
```

7. On Pi LCD, open Smart UI:

```text
http://PI_IP:5001/
```

8. In the Smart UI:

- Press `Tracking On`.
- Camera feed opens from the Pi webcam.
- Press `Detect Person` or `Center`.
- PC detects the human and returns the result.
- Pi locks the selected person.
- Press `Follow Me`.
- Pi drives motors through PCA9685 and L298N.
- If LiDAR sees an obstacle closer than the stop distance, Pi stops the motors immediately.

## Automatic Boot Flow

For final use, the best flow is:

1. PC starts `pc_vision_server.py` automatically.
2. Pi powers on.
3. Pi waits for network.
4. Pi starts `run_all.py` automatically in remote vision mode.
5. Pi LCD opens `http://127.0.0.1:5001/`.
6. User presses tracking controls on the Smart UI.

### Pi Autostart

Run this once on the Raspberry Pi:

```bash
cd /path/to/dummy-main
./setup_pi_remote_autostart.sh PC_IP 7000
```

Example:

```bash
./setup_pi_remote_autostart.sh 192.168.1.20 7000
```

This installs a systemd service:

```text
smart-trolley-pi.service
```

Check service status:

```bash
systemctl status smart-trolley-pi.service
```

Watch live logs:

```bash
journalctl -u smart-trolley-pi.service -f
```

Restart manually:

```bash
sudo systemctl restart smart-trolley-pi.service
```

Stop manually:

```bash
sudo systemctl stop smart-trolley-pi.service
```

### PC Autostart Option

On Linux PC, create a startup service or add this command to your startup apps:

```bash
cd /path/to/dummy-main && ./run_pc_vision.sh
```

For first testing, keep the PC server manual. After everything works, make it autostart.

## Full Power-On Sequence

Use this for smooth operation:

1. PC powers on.
2. PC vision server starts on port `7000`.
3. Pi powers on.
4. Pi connects to Wi-Fi/LAN.
5. Pi service starts on port `5001`.
6. Pi webcam opens.
7. PCA9685 motor driver initializes over I2C.
8. Smart UI loads on the 7 inch LCD.
9. LiDAR safety bridge starts and updates obstacle distance.
10. User presses `Tracking On`.
11. Pi streams frames to PC.
12. PC detects human and sends target result to Pi.
13. User locks target and starts follow mode.
14. Pi sends motor commands locally.
15. Pi stops immediately if target is lost, follow is stopped, or LiDAR sees a close obstacle.

## Troubleshooting Checklist

### PC Vision Server Not Working

Check:

```bash
curl http://PC_IP:7000/health
```

If it fails:

- Make sure `./run_pc_vision.sh` is running on the PC.
- Make sure the PC firewall allows port `7000`.
- Make sure Pi and PC are on the same network.

### Pi Cannot Reach PC

Run on Pi:

```bash
ping PC_IP
curl http://PC_IP:7000/health
```

If `ping` works but `curl` fails, check the PC firewall.

### Camera Not Opening

Run on Pi:

```bash
ls /dev/video*
```

If no camera appears, reconnect the webcam and reboot.

### PCA9685 Not Detected

Run on Pi:

```bash
i2cdetect -y 1
```

You should see the PCA9685 I2C address, commonly `0x40`.

### LiDAR Safety Not Updating

Run on Pi:

```bash
ros2 topic list
ros2 topic echo /scan
```

If `/scan` is missing, start or fix the YDLidar ROS2 driver first.

## Notes

- Use `SMART_TROLLEY_VISION_MODE=local` if you want the old all-in-one behavior.
- Use `SMART_TROLLEY_VISION_MODE=auto` if you want the Pi to try the PC first and fall back to local detection.
- Use `SMART_TROLLEY_VISION_MODE=remote` on the Pi to avoid loading YOLO models there.
- The Pi must still have OpenCV because it captures webcam frames and draws the overlay.
- Keep motor stopping on the Pi. Do not rely on the PC for emergency stop.
