"""Durable write-ahead readings and per-device sequences (T-2.1, T-2.2)."""
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from mqtt.schemas import ReadingPayload


class Buffer:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(Path(__file__).with_name('schema.sql').read_text())
        self.db.execute('CREATE TABLE IF NOT EXISTS device_sequences (device_id TEXT PRIMARY KEY, last_sequence INTEGER NOT NULL)')
        self.db.commit()

    def capture(self, *, tenant_id, device_id, sensor_type, value, unit, timestamp):
        # Serialize allocation with insertion, including across separate processes.
        self.db.execute('BEGIN IMMEDIATE')
        try:
            row = self.db.execute('SELECT last_sequence FROM device_sequences WHERE device_id = ?', (device_id,)).fetchone()
            # Preserve monotonicity when upgrading a buffer containing old readings.
            existing = self.db.execute('SELECT COALESCE(MAX(sequence_no), 0) FROM sensor_readings WHERE device_id = ?', (device_id,)).fetchone()[0]
            sequence = max(row[0] if row else 0, existing) + 1
            payload = ReadingPayload(tenant_id=tenant_id, device_id=device_id, sensor_type=sensor_type, value=value, unit=unit, timestamp=timestamp, sequence_no=sequence)
            self.db.execute('INSERT INTO device_sequences VALUES (?, ?) ON CONFLICT(device_id) DO UPDATE SET last_sequence=excluded.last_sequence', (device_id, sequence))
            self.db.execute('INSERT INTO sensor_readings (tenant_id, device_id, sensor_type, value, unit, timestamp, sequence_no) VALUES (?, ?, ?, ?, ?, ?, ?)', (payload.tenant_id, payload.device_id, payload.sensor_type, payload.value, payload.unit, payload.timestamp.isoformat(timespec='microseconds').replace('+00:00', 'Z'), sequence))
            self.db.commit()
            return payload
        except BaseException:
            self.db.rollback()
            raise

    def pending(self, limit=50):
        return self.db.execute('SELECT * FROM sensor_readings WHERE published_at IS NULL ORDER BY timestamp, id LIMIT ?', (limit,)).fetchall()

    def mark_sent(self, row_id):
        with self.db:
            self.db.execute('UPDATE sensor_readings SET published_at = ? WHERE id = ? AND published_at IS NULL', (datetime.now(timezone.utc).isoformat(), row_id))

    def mark_failed(self, row_id):
        with self.db:
            self.db.execute('UPDATE sensor_readings SET retry_count = retry_count + 1 WHERE id = ? AND published_at IS NULL', (row_id,))

    def close(self):
        self.db.close()
