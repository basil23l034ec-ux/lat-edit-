import threading
import logging
import time
import queue

logger = logging.getLogger(__name__)

# Try to import bluezero (Only works on Linux/Raspberry Pi with BlueZ)
try:
    from bluezero import peripheral
    BLE_SUPPORTED = True
except ImportError:
    BLE_SUPPORTED = False

DEVICE_NAME = 'MYCART_PI'
SERVICE_UUID = '00001234-0000-1000-8000-00805f9b34fb'
CMD_CHAR_UUID = '00001235-0000-1000-8000-00805f9b34fb'
STATUS_CHAR_UUID = '00001236-0000-1000-8000-00805f9b34fb'

class BLEState:
    connected = False
    status = "STATUS:STOPPED"

class TrolleyBLE:
    def __init__(self, cmd_callback, disconnect_callback):
        self.cmd_callback = cmd_callback
        self.disconnect_callback = disconnect_callback
        self.thread = None
        self.running = False
        self._peripheral = None
        self.status_queue = queue.Queue()

    def start(self):
        self.running = True
        self.thread = threading.Thread(target=self._run_ble_loop, daemon=True)
        self.thread.start()

    def stop(self):
        self.running = False
        if self._peripheral:
            try:
                self._peripheral.quit()
            except:
                pass

    def send_status(self, status):
        BLEState.status = status
        self.status_queue.put(status)

    def _on_cmd_write(self, value, options):
        try:
            # Bluezero returns a list of ints.
            cmd = bytes(value).decode('utf-8', errors='ignore').strip()
            print(f"[{DEVICE_NAME}] BLE Command received: {cmd}")
            if self.cmd_callback:
                self.cmd_callback(cmd)
        except Exception as e:
            print(f"[{DEVICE_NAME}] BLE Write Error: {e}")

    def _on_status_read(self, options):
        return list(bytearray(BLEState.status.encode('utf-8')))

    def _on_status_notify(self, notifying, characteristic):
        pass

    def _run_ble_loop(self):
        if not BLE_SUPPORTED:
            self._simulate_ble_loop()
            return
            
        while self.running:
            try:
                from bluezero import peripheral
                self._peripheral = peripheral.Peripheral(SERVICE_UUID, DEVICE_NAME, appearance=0x0340)
                
                self._peripheral.add_service(srv_id=1, uuid=SERVICE_UUID, primary=True)
                
                self._peripheral.add_characteristic(
                    srv_id=1, chr_id=1, uuid=CMD_CHAR_UUID,
                    value=[], notifying=False,
                    flags=['write', 'write-without-response'],
                    read_callback=None,
                    write_callback=self._on_cmd_write,
                    notify_callback=None
                )
                
                self._peripheral.add_characteristic(
                    srv_id=1, chr_id=2, uuid=STATUS_CHAR_UUID,
                    value=list(bytearray(BLEState.status.encode('utf-8'))), 
                    notifying=True,
                    flags=['read', 'notify'],
                    read_callback=self._on_status_read,
                    write_callback=None,
                    notify_callback=self._on_status_notify
                )
                
                def on_connect(device_address):
                    print(f"[{DEVICE_NAME}] BLE Connected to {device_address}")
                    BLEState.connected = True
                    self.send_status("STATUS:CONNECTED")
                    
                def on_disconnect(adapter_address, device_address):
                    print(f"[{DEVICE_NAME}] BLE Disconnected from {device_address}")
                    BLEState.connected = False
                    if self.disconnect_callback:
                        self.disconnect_callback()
                        
                self._peripheral.on_connect = on_connect
                self._peripheral.on_disconnect = on_disconnect
                
                # Background thread to handle queue and update notifications
                def status_updater():
                    while self.running and getattr(self, '_peripheral', None):
                        try:
                            status = self.status_queue.get(timeout=1)
                            # Get the characteristic by traversing the BLE structure
                            for service in self._peripheral.app.services:
                                for char in service.characteristics:
                                    if char.uuid.lower() == STATUS_CHAR_UUID.lower():
                                        char.set_value(list(bytearray(status.encode('utf-8'))))
                        except queue.Empty:
                            continue
                        except Exception as e:
                            pass
                            
                threading.Thread(target=status_updater, daemon=True).start()
                
                print(f"[{DEVICE_NAME}] Starting BLE Peripheral Server...")
                self._peripheral.publish()
            except Exception as e:
                print(f"[{DEVICE_NAME}] BLE Peripheral crashed or failed to start: {e}. Retrying layout...")
                time.sleep(5)

    def _simulate_ble_loop(self):
        print(f"[{DEVICE_NAME}] bluezero not found. BLE Server running in mock simulation mode.")
        while self.running:
            try:
                status = self.status_queue.get(timeout=2)
                print(f"[{DEVICE_NAME}] (Simulated) Status updated: {status}")
            except queue.Empty:
                pass


trolley_ble = None

def init_ble(cmd_cb, disconn_cb):
    global trolley_ble
    trolley_ble = TrolleyBLE(cmd_cb, disconn_cb)
    trolley_ble.start()
    return trolley_ble
