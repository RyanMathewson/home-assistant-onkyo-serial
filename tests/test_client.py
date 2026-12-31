"""Tests for the protocol client, using replies captured from a TX-SR806.

Uses only the standard library. Run from the repository root:
    python -m unittest discover -s tests
"""

import asyncio
import importlib.util
from pathlib import Path
import sys
import types
import unittest

COMPONENT = Path(__file__).parent.parent / "custom_components" / "onkyo_serial"
sys.modules.setdefault("serialx", types.ModuleType("serialx"))


def load(name):
    spec = importlib.util.spec_from_file_location(name, COMPONENT / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


client_module = load("client")
OnkyoClient = client_module.OnkyoClient


def make_client():
    client = OnkyoClient("/dev/test")
    client.changes = []
    client.add_listener(lambda: client.changes.append(1))
    return client


def queued(client):
    items = []
    while not client._queue.empty():
        items.append(client._queue.get_nowait())
    return items


class FrameTests(unittest.TestCase):
    def test_power(self):
        client = make_client()
        client._handle_frame(b"!1PWR00\x1a")
        self.assertIs(client.power, False)
        client._handle_frame(b"!1PWR01\x1a")
        self.assertIs(client.power, True)

    def test_power_on_queries_the_state_standby_does_not_answer(self):
        client = make_client()
        client._handle_frame(b"!1PWR00\x1a")
        self.assertEqual(queued(client), [])
        client._handle_frame(b"!1PWR01\x1a")
        self.assertEqual(
            queued(client),
            [
                "MVLQSTN",
                "AMTQSTN",
                "SLIQSTN",
                "LMDQSTN",
                "SWLQSTN",
                "CTLQSTN",
                "LTNQSTN",
                "RASQSTN",
                "DIMQSTN",
            ],
        )
        client._handle_frame(b"!1PWR01\x1a")
        self.assertEqual(queued(client), [])

    def test_volume_is_hex(self):
        client = make_client()
        client._handle_frame(b"!1MVL2A\x1a")
        self.assertEqual(client.volume_raw, 42)

    def test_mute(self):
        client = make_client()
        client._handle_frame(b"!1AMT01\x1a")
        self.assertIs(client.muted, True)
        client._handle_frame(b"!1AMT00\x1a")
        self.assertIs(client.muted, False)

    def test_source(self):
        client = make_client()
        client._handle_frame(b"!1SLI10\x1a")
        self.assertEqual(client.source_code, "10")

    def test_listening_mode_queries_the_input(self):
        client = make_client()
        client._handle_frame(b"!1LMD0C\x1a")
        self.assertEqual(client.listening_mode, "0C")
        self.assertEqual(queued(client), ["SLIQSTN"])

    def test_subwoofer_level(self):
        client = make_client()
        client._handle_frame(b"!1SWL+C\x1a")
        self.assertEqual(client.subwoofer_level, 12)
        client._handle_frame(b"!1SWL-F\x1a")
        self.assertEqual(client.subwoofer_level, -15)
        client._handle_frame(b"!1SWL00\x1a")
        self.assertEqual(client.subwoofer_level, 0)
        self.assertEqual(len(client.changes), 3)

    def test_center_level(self):
        client = make_client()
        client._handle_frame(b"!1CTL-C\x1a")
        self.assertEqual(client.center_level, -12)
        self.assertIsNone(client.subwoofer_level)
        client._handle_frame(b"!1CTL00\x1a")
        self.assertEqual(client.center_level, 0)

    def test_late_night(self):
        client = make_client()
        client._handle_frame(b"!1LTN00\x1a")
        self.assertEqual(client.late_night, "00")
        client._handle_frame(b"!1LTN02\x1a")
        self.assertEqual(client.late_night, "02")

    def test_re_eq(self):
        client = make_client()
        client._handle_frame(b"!1RAS01\x1a")
        self.assertIs(client.re_eq, True)
        client._handle_frame(b"!1RAS00\x1a")
        self.assertIs(client.re_eq, False)
        client._handle_frame(b"!1RAS07\x1a")
        self.assertIs(client.re_eq, False)

    def test_dimmer(self):
        client = make_client()
        client._handle_frame(b"!1DIM01\x1a")
        self.assertEqual(client.dimmer, "01")
        self.assertEqual(len(client.changes), 1)

    def test_bad_subwoofer_level_is_ignored(self):
        client = make_client()
        client._handle_frame(b"!1SWL+C\x1a")
        client._handle_frame(b"!1SWLZZ\x1a")
        self.assertEqual(client.subwoofer_level, 12)

    def test_not_available_changes_nothing(self):
        client = make_client()
        client._handle_frame(b"!1LMD0C\x1a")
        client._handle_frame(b"!1SLI10\x1a")
        client._handle_frame(b"!1MVL2A\x1a")
        client.changes.clear()
        for frame in (b"!1LMDN/A\x1a", b"!1SLIN/A\x1a", b"!1MVLN/A\x1a"):
            client._handle_frame(frame)
        self.assertEqual(client.listening_mode, "0C")
        self.assertEqual(client.source_code, "10")
        self.assertEqual(client.volume_raw, 42)
        self.assertEqual(client.changes, [])

    def test_duplicates_do_not_notify(self):
        client = make_client()
        client._handle_frame(b"!1MVL2A\x1a")
        client._handle_frame(b"!1MVL2A\x1a")
        self.assertEqual(len(client.changes), 1)

    def test_garbage_is_ignored(self):
        client = make_client()
        for frame in (b"\x1a", b"noise\x1a", b"!1\x1a", b"!1MVLZZ\x1a", b"!1PWR99\x1a"):
            client._handle_frame(frame)
        self.assertIsNone(client.power)
        self.assertIsNone(client.volume_raw)
        self.assertEqual(client.changes, [])

    def test_noise_before_a_frame_is_skipped(self):
        client = make_client()
        client._handle_frame(b"\xff\x00!1MVL2B\x1a")
        self.assertEqual(client.volume_raw, 43)


class ReadLoopTests(unittest.IsolatedAsyncioTestCase):
    async def run_with(self, *chunks):
        client = make_client()
        reader = asyncio.StreamReader()
        for chunk in chunks:
            reader.feed_data(chunk)
        reader.feed_eof()
        with self.assertRaises(ConnectionError):
            await client._read_loop(reader)
        return client

    async def test_frames_split_across_reads(self):
        client = await self.run_with(b"!1M", b"VL2A\x1a!", b"1SLI1", b"0\x1a")
        self.assertEqual(client.volume_raw, 42)
        self.assertEqual(client.source_code, "10")

    async def test_several_frames_in_one_read(self):
        client = await self.run_with(b"!1MVL2A\x1a!1SLI10\x1a!1PWR01\x1a")
        self.assertEqual(client.volume_raw, 42)
        self.assertEqual(client.source_code, "10")
        self.assertIs(client.power, True)

    async def test_first_frame_marks_connected(self):
        client = make_client()
        reader = asyncio.StreamReader()
        reader.feed_data(b"!1PWR01\x1a")
        task = asyncio.create_task(client._read_loop(reader))
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        self.assertTrue(client.connected)
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


class WriteTests(unittest.IsolatedAsyncioTestCase):
    def test_send_refused_while_disconnected(self):
        client = make_client()
        with self.assertRaises(ConnectionError):
            client.send("PWR01")

    async def test_commands_are_framed(self):
        client = make_client()
        client.connected = True
        client.send("PWRQSTN")

        class Writer:
            data = b""

            def write(self, data):
                Writer.data += data

            async def drain(self):
                pass

        task = asyncio.create_task(client._write_loop(Writer()))
        await asyncio.sleep(0.01)
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        self.assertEqual(Writer.data, b"!1PWRQSTN\r")


class FakeWriter:
    def __init__(self):
        self.closed_fully = False

    def write(self, data):
        pass

    async def drain(self):
        pass

    def close(self):
        pass

    async def wait_closed(self):
        await asyncio.sleep(0)
        self.closed_fully = True


class SessionCloseTests(unittest.IsolatedAsyncioTestCase):
    async def open_session(self, writer):
        reader = asyncio.StreamReader()

        async def fake_open(**kwargs):
            self.assertTrue(kwargs["exclusive"])
            return reader, writer

        client_module.serialx.open_serial_connection = fake_open
        return reader

    async def test_port_fully_closed_when_connection_ends(self):
        writer = FakeWriter()
        reader = await self.open_session(writer)
        reader.feed_eof()
        with self.assertRaises(ConnectionError):
            await make_client()._session()
        self.assertTrue(writer.closed_fully)

    async def test_port_fully_closed_when_cancelled(self):
        writer = FakeWriter()
        await self.open_session(writer)
        task = asyncio.create_task(make_client()._session())
        await asyncio.sleep(0.01)
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        self.assertTrue(writer.closed_fully)


class TestPortTests(unittest.IsolatedAsyncioTestCase):
    async def test_port_opened_and_closed(self):
        writer = FakeWriter()
        opened = []

        async def fake_open(**kwargs):
            opened.append(kwargs["url"])
            return asyncio.StreamReader(), writer

        client_module.serialx.open_serial_connection = fake_open
        await client_module.async_test_port("esphome-hass://esphome/id?port_name=x")
        self.assertEqual(opened, ["esphome-hass://esphome/id?port_name=x"])
        self.assertTrue(writer.closed_fully)

    async def test_open_failure_is_raised(self):
        async def fake_open(**kwargs):
            raise FileNotFoundError(kwargs["url"])

        client_module.serialx.open_serial_connection = fake_open
        with self.assertRaises(FileNotFoundError):
            await client_module.async_test_port("/dev/missing")


class RecoveryTests(unittest.IsolatedAsyncioTestCase):
    async def test_failed_session_disconnects_and_retries(self):
        client = make_client()
        client.connected = True
        attempts = []

        async def failing_session():
            attempts.append(1)
            raise ConnectionError("gone")

        client._session = failing_session
        original = client_module.RECONNECT_DELAY
        client_module.RECONNECT_DELAY = 0.001
        try:
            task = asyncio.create_task(client.run())
            await asyncio.sleep(0.05)
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        finally:
            client_module.RECONNECT_DELAY = original
        self.assertFalse(client.connected)
        self.assertGreater(len(attempts), 1)

    async def test_silence_raises(self):
        client = make_client()
        original = (client_module.POLL_INTERVAL, client_module.SILENCE_LIMIT)
        client_module.POLL_INTERVAL = 0.001
        client_module.SILENCE_LIMIT = 0
        client._last_rx = 0.0
        try:
            with self.assertRaises(ConnectionError):
                await client._poll_loop()
        finally:
            client_module.POLL_INTERVAL, client_module.SILENCE_LIMIT = original


if __name__ == "__main__":
    unittest.main()


class LevelTests(unittest.TestCase):
    def test_round_trip(self):
        for level in range(-15, 16):
            self.assertEqual(
                client_module.parse_level(client_module.format_level(level)), level
            )

    def test_format(self):
        self.assertEqual(client_module.format_level(12), "+C")
        self.assertEqual(client_module.format_level(-15), "-F")
        self.assertEqual(client_module.format_level(0), "00")
        self.assertEqual(client_module.format_level(1), "+1")

    def test_format_out_of_range(self):
        with self.assertRaises(ValueError):
            client_module.format_level(16)

    def test_parse_rejects_garbage(self):
        for value in ("C", "+", "+CC", "1C", "+G"):
            with self.assertRaises(ValueError):
                client_module.parse_level(value)


class CommandPatternTests(unittest.TestCase):
    def test_accepts(self):
        for command in ("LMDMOVIE", "AMTTG", "SWL+C", "CTL-3", "SWL00", "MVL2A"):
            self.assertRegex(command, client_module.COMMAND_PATTERN)

    def test_rejects(self):
        bad = ("!1PWR01", "pwr01", "PWR", "PWR 01", "PWR01\r", "PWR01\n", "SWL+C;")
        for command in bad:
            self.assertNotRegex(command, client_module.COMMAND_PATTERN)
