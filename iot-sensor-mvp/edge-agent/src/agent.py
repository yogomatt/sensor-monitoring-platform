"""Polling and ordered QoS 1 replay for the edge buffer (T-2.1)."""
import logging
import time

from mqtt.schemas import ReadingPayload

log = logging.getLogger(__name__)


class Agent:
    def __init__(self, buffer, sensors, publisher, tenant_id, device_id):
        self.buffer = buffer
        self.sensors = sensors
        self.publisher = publisher
        self.tenant_id = tenant_id
        self.device_id = device_id

    def cycle(self):
        for sensor in self.sensors:
            try:
                reading = sensor.read()
            except Exception:
                log.exception('Sensor read failed')
                continue
            # Storage failures must stop the agent, not silently discard a reading.
            self.buffer.capture(tenant_id=self.tenant_id, device_id=self.device_id, **reading)
        for row in self.buffer.pending():
            payload = ReadingPayload(**{key: row[key] for key in ('tenant_id', 'device_id', 'sensor_type', 'value', 'unit', 'timestamp', 'sequence_no')})
            try:
                acknowledged = self.publisher.publish(payload.topic, payload.model_dump_json())
            except Exception:
                log.exception('MQTT publish failed')
                acknowledged = False
            if not acknowledged:
                self.buffer.mark_failed(row['id'])
                break
            self.buffer.mark_sent(row['id'])

    def run(self, interval=300):
        while True:
            self.cycle()
            time.sleep(interval)
