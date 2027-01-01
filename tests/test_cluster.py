"""Run the real Telnet loop against a small fake DX cluster on localhost."""

import asyncio
import dataclasses

import pytest

from dxbot import cluster

SPOT = "DX de DL1ABC:     14025.0  3D2XYZ       CW up 1                        1234Z\r\n"


class FakeCluster:
    def __init__(self, lines, close_after=True):
        self.lines = lines
        self.close_after = close_after
        self.connections = 0
        self.received = []
        self.server = None

    async def handle(self, reader, writer):
        self.connections += 1
        writer.write(b"login: ")
        for line in self.lines:
            writer.write(line.encode())
        await writer.drain()
        # collect what the bot sends (login, CLEAR/... commands) for a moment
        data = b""
        loop = asyncio.get_running_loop()
        end = loop.time() + 0.5
        while (left := end - loop.time()) > 0:
            try:
                chunk = await asyncio.wait_for(reader.read(1000), timeout=left)
            except asyncio.TimeoutError:
                break
            if not chunk:
                break
            data += chunk
        self.received.append(data.decode(errors="replace"))
        if self.close_after:
            writer.close()
        else:
            await asyncio.sleep(3600)

    async def __aenter__(self):
        self.server = await asyncio.start_server(self.handle, "127.0.0.1", 0)
        self.port = self.server.sockets[0].getsockname()[1]
        return self

    async def __aexit__(self, *exc):
        self.server.close()


async def run_until(settings, predicate, timeout=10):
    spots, admin = [], []

    async def on_spot(spot):
        spots.append(spot)

    async def notify(text):
        admin.append(text)

    task = asyncio.create_task(cluster.monitor_cluster(settings, on_spot, notify))
    try:
        async with asyncio.timeout(timeout):
            while not predicate(spots, admin):
                await asyncio.sleep(0.05)
    finally:
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    return spots, admin


@pytest.mark.asyncio
async def test_receives_spot_and_reconnects(settings, tmp_log_dir, monkeypatch):
    monkeypatch.setattr(cluster, "LOGIN_DELAY", 0.01)
    async with FakeCluster(["Hello\r\n", SPOT, "WWV de W0MU <18>: SFI=70\r\n"]) as fake:
        s = dataclasses.replace(settings, telnet_port=fake.port, reconnect_interval=0)
        spots, admin = await run_until(s, lambda sp, ad: fake.connections >= 2 and sp)

    assert spots[0].target_call == "3D2XYZ"
    assert spots[0].band == "20m"
    assert any("verloren" in a for a in admin)  # admin told about the drop
    assert any("CLEAR/SPOTS" in r for r in fake.received)
    assert list(tmp_log_dir.glob("dx_log_*.csv"))


@pytest.mark.asyncio
async def test_silent_connection_times_out(settings, monkeypatch):
    monkeypatch.setattr(cluster, "LOGIN_DELAY", 0.01)
    async with FakeCluster([], close_after=False) as fake:
        s = dataclasses.replace(settings, telnet_port=fake.port, read_timeout=1, reconnect_interval=0)
        _, admin = await run_until(s, lambda sp, ad: any("keine Daten" in a for a in ad))
    assert fake.connections >= 1

