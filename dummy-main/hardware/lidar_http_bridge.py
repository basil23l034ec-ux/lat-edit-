import json
import math
import os
from urllib import request as urlrequest

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import LaserScan


ROBOT_URL = os.environ.get("SMART_TROLLEY_ROBOT_URL", "http://127.0.0.1:5001").rstrip("/")
FRONT_DEGREES = float(os.environ.get("SMART_TROLLEY_LIDAR_FRONT_DEGREES", "30"))


class LidarHttpBridge(Node):
    def __init__(self):
        super().__init__("smart_trolley_lidar_http_bridge")
        self.create_subscription(LaserScan, "/scan", self.on_scan, 10)
        self.get_logger().info("Forwarding /scan safety distances to %s/robot/lidar" % ROBOT_URL)

    def on_scan(self, msg):
        valid = [r for r in msg.ranges if math.isfinite(r) and r > msg.range_min and r < msg.range_max]
        if not valid:
            return

        half_sector = math.radians(FRONT_DEGREES / 2.0)
        front = []
        angle = msg.angle_min
        for distance in msg.ranges:
            if -half_sector <= angle <= half_sector and math.isfinite(distance) and distance > msg.range_min and distance < msg.range_max:
                front.append(distance)
            angle += msg.angle_increment

        payload = {
            "front_m": round(min(front), 3) if front else None,
            "min_m": round(min(valid), 3),
        }
        self.post(payload)

    def post(self, payload):
        data = json.dumps(payload).encode("utf-8")
        req = urlrequest.Request(
            ROBOT_URL + "/robot/lidar",
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            urlrequest.urlopen(req, timeout=0.25).read()
        except Exception as exc:
            self.get_logger().warn("Could not post LiDAR update: %s" % exc)


def main():
    rclpy.init()
    node = LidarHttpBridge()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
