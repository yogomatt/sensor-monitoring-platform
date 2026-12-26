# Edge agent

The MVP edge agent contains the SQLite buffer, payload validation, persistent device sequence counter and polling/replay implementation. Remaining work is tracked in the [MVP task plan](../specs/tasks.md).

- [MVP requirements](../specs/requirements.md): R-EDGE-1 and R-EDGE-2 addressed by T-1.1.
- T-1.2 implements the payload contracts supporting R-EDGE-1 and R-EDGE-7, traced to ADR-002. Persistent sequence allocation is implemented in T-2.2.
- [MVP design](../specs/design.md)
- [ADR-002](../../docs/adr/ADR-002-edge-mqtt-sqlite.md)

Keep component documentation in this README. Record task completion in the [MVP task plan](../specs/tasks.md); do not create standalone task or completion reports.

## Polling and replay (T-2.1, T-2.2)

Use Python 3.11 and install the dependencies below. Set `TENANT_ID`, `DEVICE_ID`, `MQTT_ENDPOINT`, `MQTT_CA_FILE`, `MQTT_CERT_FILE`, `MQTT_KEY_FILE`, and `SENSOR_FACTORY`, then run `python3 src/main.py`. `BUFFER_PATH` defaults to `sensor-buffer.sqlite3`; `POLL_INTERVAL_SECONDS` defaults to 300. Keep the buffer on persistent storage.

`SENSOR_FACTORY` has the form `module:function`; the importable function returns an iterable of sensor readers. Each reader's `read()` returns a dictionary with `sensor_type`, `value`, `unit`, and UTC `timestamp`. The project does not yet specify a hardware sensor or provide its reader; a deployment must supply one. Captures and sequence allocation commit together before publishing. Each cycle attempts up to 50 pending readings in timestamp order and stops on the first failed acknowledgment. QoS 1 PUBACK marks a reading sent; a crash after acknowledgment can cause a safe duplicate replay. No buffer eviction or heartbeat emission is implemented, in accordance with the MVP design.

The loop and counter were checked with simulated readers and acknowledgments, including a restart. Hardware and live MQTT integration remain to be verified under T-2.1.


## MQTT payloads (T-1.2)

Install dependencies with `python3 -m pip install -r requirements.txt` from this component directory. Add `src` to `PYTHONPATH` to import `mqtt.schemas`.

`ReadingPayload` validates the ADR-002 reading fields, including `unit` and a nonnegative integer `sequence_no`. Its `topic` property returns `iot/{tenant_id}/{device_id}/sensors/{sensor_type}`. Sensor types remain extensible.

`HeartbeatPayload` requires `tenant_id`, `device_id`, `timestamp`, `sequence_no`, `agent_version`, `buffer_depth`, and `uptime_seconds`. Its topic is `iot/{tenant_id}/{device_id}/status/heartbeat`. The required heartbeat sequence number is the approved T-1.2 clarification of R-EDGE-7, serving the same deduplication purpose as reading sequence numbers. Both message types use the per-device counter; allocation uses the T-2.2 counter when heartbeat emission is implemented. Heartbeat emission remains outside the MVP scope.

```python
from mqtt.schemas import ReadingPayload, validate_payload

reading = ReadingPayload(
    tenant_id="acme-corp",
    device_id="pi-001",
    sensor_type="temperature",
    value=23.4,
    unit="celsius",
    timestamp="2026-06-23T14:05:00Z",
    sequence_no=10482,
)
topic = reading.topic
payload_json = reading.model_dump_json()
validated = validate_payload(topic, payload_json)
```

Timestamps must have a UTC timezone and serialize as ISO 8601 strings. Topic identifiers must be nonempty single levels without MQTT wildcards or NUL. Validation rejects unknown fields, non-finite readings, and coerced numeric values (including booleans). Buffer metadata must be excluded when constructing payloads from SQLite rows.

`validate_payload(topic, payload)` accepts a decoded dictionary or JSON text/bytes, selects the reading or heartbeat schema, and rejects mismatched tenant, device, or sensor identifiers and unsupported topic shapes. Payload validation raises Pydantic `ValidationError`; topic validation raises `ValueError`. Matching a topic is a consistency check; device authorization remains the responsibility of IoT Core ACLs.
