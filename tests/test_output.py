"""Choosing and setting an output. With AUDIO_TESTS set, also plays to a silent sink and decodes what comes out."""

import json
import os
import struct
import subprocess
import time
import wave

import deck
import numpy as np
import pytest

from tapeforge import cli, output
from tapeforge.convert import load
from tapeforge.errors import TapeError


def route(index, name, kind, available, ports, profiles, direction="Output"):
    return {"index": index, "direction": direction, "name": f"[Out] {name}", "description": name,
            "available": available, "info": [1, "port.type", kind], "devices": ports, "profiles": profiles}


def active(index, port, volumes, base=1.0):
    return {"index": index, "direction": "Output", "device": port,
            "props": {"mute": True, "channelVolumes": volumes, "volumeBase": base}}


class FakePipeWire:
    """A PC with HDMI and a headphone socket, and a USB card that is off until something is plugged in."""

    def __init__(self, usb="no", base=1.0, receiver=False):
        self.commands = []
        self.objects = {
            51: ({"media.class": "Audio/Device", "device.name": "pci", "device.bus": "pci", "device.api": "alsa"},
                 {"Profile": [{"index": 1}], "Route": [active(6, 6, [0.1, 0.1])], "EnumRoute": [
                     route(2, "HDMI", "hdmi", "yes", [2], [1]), route(3, "Speaker", "speaker", "unknown", [3], [2]),
                     route(5, "Mic", "mic", "unknown", [5], [1], "Input"),
                     route(6, "Headphones", "headphones", "yes", [6], [1])]}),
            103: ({"media.class": "Audio/Device", "device.name": "usb", "device.bus": "usb", "device.api": "alsa",
                   "device.description": "USB Audio"},
                  {"Profile": [{"index": 0}], "EnumRoute": [route(1, "Line Out", "line", usb, [1], [1])]}),
            110: ({"media.class": "Audio/Device", "device.name": "ears", "device.api": "bluez5"},
                  {"EnumRoute": [route(0, "Headset", "headset", "yes", [0], [1])],
                   "EnumProfile": [{"index": 1, "name": "headset-head-unit"}]}),
            145: ({"media.class": "Audio/Sink", "device.id": 51, "card.profile.device": 6, "object.serial": 900}, {}),
        }
        if receiver:  # in the call profile, as if a call had just ended
            self.objects[120] = (
                {"media.class": "Audio/Device", "device.name": "bluez_card.1", "device.api": "bluez5",
                 "device.description": "Tape Adapter"},
                {"Profile": [{"index": 1}], "Route": [active(0, 1, [0.4, 0.4])],
                 "EnumProfile": [{"index": 0, "name": "off"}, {"index": 1, "name": "headset-head-unit"},
                                 {"index": 131, "name": "a2dp-sink"}],
                 "EnumRoute": [route(0, "headphone-output", "headphone", "yes", [1], [1, 131])]})
        self.base = base

    def run(self, *command):
        if command[0] == "pw-dump":
            return json.dumps([{"id": n, "info": {"props": p, "params": q}} for n, (p, q) in self.objects.items()])
        number, what, values = int(command[2]), command[3], json.loads(command[4])
        assert values.pop("save") is False
        self.commands.append((number, what, values))
        params = self.objects[number][1]
        if what == "Profile":
            params["Profile"] = [values]
            self.objects.pop(200, None)
            if (number, values["index"]) in ((103, 1), (120, 131)):
                self.objects[200] = ({"media.class": "Audio/Sink", "device.id": number, "card.profile.device": 1,
                                      "object.serial": 901}, {})
                params["Route"] = [active(1 if number == 103 else 0, 1, [0.4, 0.4], self.base)]
            else:
                params["Route"] = []
        elif "props" in values:
            params["Route"][0]["props"] |= values["props"]
        return ""

    def volumes(self, number):
        return self.objects[number][1]["Route"][0]["props"]


@pytest.fixture
def pipewire(monkeypatch):
    def make(**options):
        fake = FakePipeWire(**options)
        monkeypatch.setattr(output, "_run", fake.run)
        return fake
    return make


def test_only_sockets_for_a_deck_are_listed(pipewire, capsys):
    pipewire()
    assert cli.main(["outputs"]) == 0
    assert capsys.readouterr().out == "1  Built-in: Headphones\n2  USB Audio: Line Out (nothing plugged in)\n"


def test_a_plugged_in_usb_card_comes_first(pipewire):
    pipewire(usb="yes")
    assert [o.name for o in output.outputs()] == ["USB Audio: Line Out", "Built-in: Headphones"]


def test_bluetooth_is_listed_last_and_never_in_its_call_profile(pipewire):
    fake = pipewire(receiver=True)
    found = output.outputs()
    assert [o.name for o in found] == [
        "Built-in: Headphones", "Bluetooth: Tape Adapter", "USB Audio: Line Out"]
    with output.ready(output.find("bluetooth", found)) as serial:
        assert serial == 901
        assert fake.objects[120][1]["Profile"][0]["index"] == 131
        assert fake.volumes(120)["channelVolumes"] == [1, 1]
    assert fake.commands[-1] == (120, "Profile", {"index": 1})


def test_play_to_the_computer_says_how(pipewire, tape, monkeypatch, capsys):
    pipewire()
    monkeypatch.setattr(output, "play", lambda *_args, **_options: print("  played"))
    assert cli.main(["play", "--to", "computer", str(tape[0].path)]) == 0
    said = capsys.readouterr().out
    assert said.index("EAR socket") < said.index('LOAD ""') < said.index("played")


def test_choosing(pipewire):
    pipewire()
    found = output.outputs()
    assert output.find(None, found) == output.find("1", found) == output.find("headph", found)
    assert output.find("usb", found).usb
    for wrong in ("tuba", "u", "9"):
        with pytest.raises(TapeError, match="matches"):
            output.find(wrong, found)


def test_headphones_go_to_full_level_and_back(pipewire):
    fake = pipewire()
    with output.ready(output.outputs()[0]) as serial:
        assert serial == 900
        assert (fake.volumes(51)["channelVolumes"], fake.volumes(51)["mute"]) == ([1, 1], False)
    assert (fake.volumes(51)["channelVolumes"], fake.volumes(51)["mute"]) == ([0.1, 0.1], True)


def test_volume_is_put_back_after_a_problem(pipewire):
    fake = pipewire()
    with pytest.raises(KeyboardInterrupt), output.ready(output.outputs()[0]):
        raise KeyboardInterrupt
    assert fake.volumes(51)["channelVolumes"] == [0.1, 0.1]


def test_volume_can_be_left_alone(pipewire):
    fake = pipewire()
    with output.ready(output.outputs()[0], level=False):
        pass
    assert not fake.commands


def test_a_card_that_is_off_is_switched_on_and_off_again(pipewire):
    fake = pipewire(usb="yes", base=0.25)
    with output.ready(output.outputs()[0]) as serial:
        assert serial == 901
        assert fake.volumes(103)["channelVolumes"] == [0.25, 0.25]  # 0 dB, not the most it can do
    assert fake.commands[-2] == (103, "Route", {"index": 1, "device": 1, "props": {
        "mute": True, "channelVolumes": [0.4, 0.4]}})
    assert fake.commands[-1] == (103, "Profile", {"index": 0})


def test_an_empty_socket_is_refused(pipewire):
    fake = pipewire()
    with pytest.raises(TapeError, match="Nothing is plugged into USB Audio"), output.ready(output.outputs()[1]):
        pass
    assert not fake.commands


@pytest.fixture
def tape(tmp_path):
    body = b"\xff" + bytes(range(200))
    block = body + bytes([np.bitwise_xor.reduce(np.frombuffer(body, np.uint8))])
    path = tmp_path / "a.tap"
    path.write_bytes(struct.pack("<H", len(block)) + block)
    return load(path), block


def test_level_tone(tape):
    tone = output.level_tone(tape[0])
    assert tone.seconds == pytest.approx(output.TONE_SECONDS, abs=0.01)
    assert set(tone.durations.round(9)) <= set(tape[0].durations.round(9))


@pytest.mark.skipif(not os.environ.get("AUDIO_TESTS"), reason="AUDIO_TESTS is not set")
def test_what_is_played_can_be_loaded(tape, tmp_path):
    name = f"tapeforge-test-{os.getpid()}"
    heard = tmp_path / "heard.wav"
    # The sink is silent, and goes away when this pw-cli does.
    sink = subprocess.Popen(["pw-cli"], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, text=True)
    recorder = None
    try:
        sink.stdin.write("create-node adapter { factory.name=support.null-audio-sink media.class=Audio/Sink "
                         f"node.name={name} audio.position=[FL,FR] monitor.channel-volumes=true }}\n")
        sink.stdin.flush()
        chosen = output._until(lambda: next((o for o in output.outputs(virtual=True) if o.key == name), None), "no sink")
        number = next(n for n, (p, _) in output._objects().items() if p.get("node.name") == name)
        quiet = [0.1, 0.1]
        output._set(number, "Props", channelVolumes=quiet)
        recorder = subprocess.Popen(["pw-record", "--target", name, "-P", '{ "stream.capture.sink": true }',
                                     "--rate", "48000", "--channels", "1", str(heard)])
        time.sleep(0.5)
        output.play(tape[0], chosen)
        time.sleep(0.3)
        assert output._objects()[number][1]["Props"][0]["channelVolumes"] == pytest.approx(quiet, abs=1e-4)
    finally:
        if recorder:
            recorder.terminate()
            recorder.wait()
        sink.terminate()
        sink.wait()
        sink.stdin.close()
    with wave.open(str(heard)) as wav:
        pcm = np.frombuffer(wav.readframes(wav.getnframes()), "<i2")
    assert deck.spectrum(pcm, 48000) == [tape[1]]
    assert 0.75 < np.percentile(np.abs(pcm[np.abs(pcm) > 3000]), 50) / 32767 < 0.85
