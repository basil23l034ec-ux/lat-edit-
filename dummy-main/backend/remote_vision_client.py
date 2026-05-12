import json
import time
import uuid
from urllib import request as urlrequest
from urllib.error import URLError, HTTPError


class RemoteVisionClient:
    """Small HTTP client used by the Pi to ask a PC for heavy vision inference."""

    def __init__(self, base_url, timeout=1.5):
        self.base_url = (base_url or "").rstrip("/")
        self.timeout = float(timeout)
        self.last_error = None
        self.last_latency_ms = 0.0

    def available(self):
        return bool(self.base_url)

    def infer(self, frame, cv2, mode="person"):
        if not self.available():
            return None

        ok, buffer = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 72])
        if not ok:
            self.last_error = "Could not encode frame"
            return None

        boundary = "----smart-trolley-%s" % uuid.uuid4().hex
        body = self._build_multipart(boundary, {
            "mode": mode,
        }, {
            "frame": ("frame.jpg", "image/jpeg", buffer.tobytes()),
        })

        req = urlrequest.Request(
            self.base_url + "/infer",
            data=body,
            headers={
                "Content-Type": "multipart/form-data; boundary=%s" % boundary,
                "Content-Length": str(len(body)),
            },
            method="POST",
        )

        started = time.time()
        try:
            with urlrequest.urlopen(req, timeout=self.timeout) as response:
                payload = response.read().decode("utf-8")
                self.last_latency_ms = round((time.time() - started) * 1000.0, 1)
                self.last_error = None
                return json.loads(payload)
        except (HTTPError, URLError, TimeoutError, ValueError) as exc:
            self.last_latency_ms = round((time.time() - started) * 1000.0, 1)
            self.last_error = str(exc)
            return None

    @staticmethod
    def _build_multipart(boundary, fields, files):
        chunks = []
        for name, value in fields.items():
            chunks.extend([
                "--%s\r\n" % boundary,
                'Content-Disposition: form-data; name="%s"\r\n\r\n' % name,
                str(value),
                "\r\n",
            ])
        for name, file_info in files.items():
            filename, content_type, content = file_info
            chunks.extend([
                "--%s\r\n" % boundary,
                'Content-Disposition: form-data; name="%s"; filename="%s"\r\n' % (name, filename),
                "Content-Type: %s\r\n\r\n" % content_type,
            ])
            chunks.append(content)
            chunks.append("\r\n")
        chunks.append("--%s--\r\n" % boundary)

        body = bytearray()
        for chunk in chunks:
            if isinstance(chunk, bytes):
                body.extend(chunk)
            else:
                body.extend(chunk.encode("utf-8"))
        return bytes(body)
