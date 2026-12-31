"""ISCP over RS-232 client for older Onkyo receivers.

Observed on a TX-SR806: commands end in CR, replies end in 0x1A only and can
arrive split across reads. In standby the receiver answers PWR and AMT queries
but not MVL or SLI. Input changes from the remote or front panel are not
reported, so the input is polled while the receiver is on.

The subwoofer level (SWL) is a sign and one hex digit in whole dB, -F to +C,
with 00 for zero. The receiver steps by 0.5 dB but reports +11.5 as +B. The
center level (CTL) uses the same format, -C to +C. The receiver does not answer
the TFR tone commands, for reading or setting.

Late Night (LTN), Re-EQ (RAS) and the dimmer (DIM) are two-digit codes.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
import logging
import time

import serialx

_LOGGER = logging.getLogger(__name__)

TERMINATOR = b"\x1a"
SEND_GAP = 0.1  # seconds between commands
POLL_INTERVAL = 5  # seconds
FULL_REFRESH_EVERY = 12  # polls
SILENCE_LIMIT = 30  # seconds with no reply before reconnecting
RECONNECT_DELAY = 5  # seconds
CLOSE_TIMEOUT = 2  # seconds
OPEN_TIMEOUT = 10  # seconds
BAUDRATE = 9600  # 8N1, the serialx default framing
# A command for send_command: three capitals, then a parameter such as QSTN,
# 1A, N/A or +C. The + is for levels like SWL+C.
COMMAND_PATTERN = r"^[A-Z0-9]{3}[A-Za-z0-9/+-]{1,10}\Z"
QUERIES = (
    "PWRQSTN",
    "MVLQSTN",
    "AMTQSTN",
    "SLIQSTN",
    "LMDQSTN",
    "SWLQSTN",
    "CTLQSTN",
    "LTNQSTN",
    "RASQSTN",
    "DIMQSTN",
)
SUBWOOFER_MIN = -15  # dB
SUBWOOFER_MAX = 12  # dB
CENTER_MIN = -12  # dB
CENTER_MAX = 12  # dB


def parse_level(value: str) -> int:
    """Parse a level such as +C, -F or 00 into whole dB."""
    if value == "00":
        return 0
    if len(value) != 2 or value[0] not in "+-":
        raise ValueError(f"Not a level: {value}")
    level = int(value[1], 16)
    return -level if value[0] == "-" else level


def format_level(level: int) -> str:
    """Format whole dB as a level such as +C, -F or 00."""
    if not -15 <= level <= 15:
        raise ValueError(f"Level out of range: {level}")
    if level == 0:
        return "00"
    return f"{'+' if level > 0 else '-'}{abs(level):X}"


async def async_test_port(port: str) -> None:
    """Open and close the port, raising if it cannot be opened."""
    async with asyncio.timeout(OPEN_TIMEOUT):
        _, writer = await serialx.open_serial_connection(url=port, baudrate=BAUDRATE)
    writer.close()
    try:
        await asyncio.wait_for(writer.wait_closed(), CLOSE_TIMEOUT)
    except (OSError, TimeoutError):
        pass


class OnkyoClient:
    """Owns the serial port and tracks the receiver's state."""

    def __init__(self, port: str) -> None:
        self.port = port
        self.connected = False
        self.power: bool | None = None
        self.volume_raw: int | None = None
        self.muted: bool | None = None
        self.source_code: str | None = None
        self.listening_mode: str | None = None
        self.subwoofer_level: int | None = None
        self.center_level: int | None = None
        self.late_night: str | None = None
        self.re_eq: bool | None = None
        self.dimmer: str | None = None
        self._listeners: list[Callable[[], None]] = []
        self._queue: asyncio.Queue[str] = asyncio.Queue()
        self._last_rx = 0.0
        self._last_error: str | None = None

    def add_listener(self, listener: Callable[[], None]) -> Callable[[], None]:
        """Register a state-change callback and return its remover."""
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener)

    def _notify(self) -> None:
        for listener in list(self._listeners):
            listener()

    def send(self, command: str) -> None:
        """Queue a command, given without the !1 prefix or terminator."""
        if not self.connected:
            raise ConnectionError(f"Receiver not connected on {self.port}")
        self._queue.put_nowait(command)

    async def run(self) -> None:
        """Hold the port open, reconnecting whenever it is lost."""
        while True:
            try:
                await self._session()
            except asyncio.CancelledError:
                raise
            except Exception as err:  # noqa: BLE001 - any failure means reconnect
                message = f"{type(err).__name__}: {err}"
                if message != self._last_error:
                    _LOGGER.warning("Connection to %s lost: %s", self.port, message)
                    self._last_error = message
            if self.connected:
                self.connected = False
                self._notify()
            await asyncio.sleep(RECONNECT_DELAY)

    async def _session(self) -> None:
        reader, writer = await serialx.open_serial_connection(
            url=self.port,
            baudrate=BAUDRATE,
            xonxoff=False,
            rtscts=False,
            exclusive=True,
        )
        self._queue = asyncio.Queue()
        self._last_rx = time.monotonic()
        tasks = [
            asyncio.create_task(self._read_loop(reader)),
            asyncio.create_task(self._write_loop(writer)),
            asyncio.create_task(self._poll_loop()),
        ]
        try:
            done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                task.result()
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            writer.close()
            # Release the port's lock before a reload or retry tries to reopen it.
            try:
                await asyncio.wait_for(writer.wait_closed(), CLOSE_TIMEOUT)
            except (OSError, TimeoutError):
                pass

    async def _read_loop(self, reader: asyncio.StreamReader) -> None:
        while True:
            try:
                frame = await reader.readuntil(TERMINATOR)
            except asyncio.IncompleteReadError as err:
                raise ConnectionError("Serial port closed") from err
            self._last_rx = time.monotonic()
            if not self.connected:
                self.connected = True
                self._last_error = None
                _LOGGER.info("Receiver connected on %s", self.port)
                self._notify()
            self._handle_frame(frame)

    async def _write_loop(self, writer: asyncio.StreamWriter) -> None:
        while True:
            command = await self._queue.get()
            writer.write(f"!1{command}\r".encode("ascii"))
            await writer.drain()
            await asyncio.sleep(SEND_GAP)

    async def _poll_loop(self) -> None:
        polls = 0
        for query in QUERIES:
            self._queue.put_nowait(query)
        while True:
            await asyncio.sleep(POLL_INTERVAL)
            if time.monotonic() - self._last_rx > SILENCE_LIMIT:
                raise ConnectionError(f"No reply for {SILENCE_LIMIT} seconds")
            polls += 1
            if polls % FULL_REFRESH_EVERY == 0:
                for query in QUERIES:
                    self._queue.put_nowait(query)
            else:
                self._queue.put_nowait("PWRQSTN")
                if self.power:
                    self._queue.put_nowait("SLIQSTN")

    def _snapshot(self) -> tuple:
        return (
            self.power,
            self.volume_raw,
            self.muted,
            self.source_code,
            self.listening_mode,
            self.subwoofer_level,
            self.center_level,
            self.late_night,
            self.re_eq,
            self.dimmer,
        )

    def _handle_frame(self, frame: bytes) -> None:
        text = frame.rstrip(TERMINATOR).decode("ascii", errors="ignore")
        start = text.rfind("!1")
        if start < 0 or len(text) < start + 6:
            return
        command, value = text[start + 2 : start + 5], text[start + 5 :]
        # N/A means the value is not available right now, not that it changed.
        if value == "N/A":
            return
        before = self._snapshot()
        if command == "PWR" and value in ("00", "01"):
            self.power = value == "01"
            if self.power and before[0] is not True:
                for query in QUERIES[1:]:
                    self._queue.put_nowait(query)
        elif command == "MVL":
            try:
                self.volume_raw = int(value, 16)
            except ValueError:
                return
        elif command == "AMT" and value in ("00", "01"):
            self.muted = value == "01"
        elif command == "SLI":
            self.source_code = value
        elif command == "LMD":
            self.listening_mode = value
            # A listening-mode change often means the input changed.
            self._queue.put_nowait("SLIQSTN")
        elif command in ("SWL", "CTL"):
            try:
                level = parse_level(value)
            except ValueError:
                return
            if command == "SWL":
                self.subwoofer_level = level
            else:
                self.center_level = level
        elif command == "LTN" and len(value) == 2:
            self.late_night = value
        elif command == "RAS" and value in ("00", "01"):
            self.re_eq = value == "01"
        elif command == "DIM" and len(value) == 2:
            self.dimmer = value
        if self._snapshot() != before:
            self._notify()
