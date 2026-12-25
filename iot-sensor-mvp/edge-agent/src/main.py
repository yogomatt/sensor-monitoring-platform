"""Edge agent entry point (T-2.1)."""
import importlib
import logging
import os

from agent import Agent
from mqtt.publisher import Publisher
from storage.buffer import Buffer


def main():
    logging.basicConfig(level=logging.INFO)
    # The configured factory supplies the deployment's hardware-specific readers.
    module, name = os.environ['SENSOR_FACTORY'].split(':', 1)
    sensors = getattr(importlib.import_module(module), name)()
    buffer = Buffer(os.environ.get('BUFFER_PATH', 'sensor-buffer.sqlite3'))
    publisher = Publisher(os.environ['MQTT_ENDPOINT'], os.environ['DEVICE_ID'], os.environ['MQTT_CA_FILE'], os.environ['MQTT_CERT_FILE'], os.environ['MQTT_KEY_FILE'])
    try:
        Agent(buffer, sensors, publisher, os.environ['TENANT_ID'], os.environ['DEVICE_ID']).run(float(os.environ.get('POLL_INTERVAL_SECONDS', '300')))
    finally:
        publisher.close()
        buffer.close()


if __name__ == '__main__':
    main()
