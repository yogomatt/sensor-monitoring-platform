"""MQTT QoS 1 publisher using mutual TLS (T-2.1)."""
import ssl
import threading

import paho.mqtt.client as mqtt


class Publisher:
    def __init__(self, endpoint, client_id, ca_file, cert_file, key_file, timeout=10):
        self.timeout = timeout
        self.connected = threading.Event()
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=client_id)
        self.client.tls_set(ca_certs=ca_file, certfile=cert_file, keyfile=key_file, tls_version=ssl.PROTOCOL_TLS_CLIENT)
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.reconnect_delay_set(min_delay=1, max_delay=120)
        self.client.connect_async(endpoint, 8883, keepalive=60)
        self.client.loop_start()

    def _on_connect(self, client, userdata, flags, reason_code, properties):
        if not reason_code.is_failure:
            self.connected.set()

    def _on_disconnect(self, client, userdata, disconnect_flags, reason_code, properties):
        self.connected.clear()

    def publish(self, topic, payload):
        if not self.connected.is_set():
            return False
        info = self.client.publish(topic, payload, qos=1)
        if info.rc != mqtt.MQTT_ERR_SUCCESS:
            return False
        info.wait_for_publish(timeout=self.timeout)
        return info.is_published()

    def close(self):
        self.client.disconnect()
        self.client.loop_stop()
