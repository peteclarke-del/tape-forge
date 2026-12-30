"""Play a tape into a cassette deck, or the computer itself, through PipeWire.

An output is a socket on a sound card, not a sink: a card with nothing plugged
in may have no sink at all until its profile is switched on. The level is set
for the length of the recording and then put back.
"""

import contextlib
import json
import subprocess
import tempfile
import time
import wave
from dataclasses import dataclass, replace
from pathlib import Path

from .convert import Recording, write
from .errors import TapeError
from .signal import Signal

# Nothing useful for a deck comes out of these.
UNSUITABLE = {"hdmi", "spdif", "iec958", "speaker"}
RATE = 48000  # what PipeWire normally runs at, so that nothing is resampled
# Square waves overshoot by up to a fifth in the sound card's filters. This is
# the loudest level that leaves room for that.
BEST_VOLUME = 0.8
TONE_SECONDS = 60


@dataclass(frozen=True)
class Output:
    key: str
    name: str
    usb: bool
    plugged: bool | None  # None when the socket cannot tell
    device: int | None = None
    route: int | None = None
    ports: tuple = ()
    profiles: tuple = ()
    node: str = ""
    bluetooth: bool = False


def _run(*command):
    try:
        done = subprocess.run(command, capture_output=True, text=True, timeout=10)
    except FileNotFoundError as error:
        raise TapeError(f"Playing needs PipeWire's {command[0]} command, which is not installed.") from error
    except subprocess.TimeoutExpired as error:
        raise TapeError("PipeWire is not answering.") from error
    if done.returncode:
        raise TapeError(f"PipeWire reported a problem: {done.stderr.strip() or command[0]}")
    return done.stdout


def _objects():
    """Everything PipeWire knows, as {id: (properties, parameters)}."""
    try:
        found = json.loads(_run("pw-dump"))
    except json.JSONDecodeError as error:
        raise TapeError("PipeWire's list of devices could not be read.") from error
    objects = {}
    for item in found:
        info = item.get("info") or {}
        objects[item["id"]] = info.get("props") or {}, info.get("params") or {}
    return objects


def _route_facts(route):
    info = route.get("info") or []
    return dict(zip(info[1::2], info[2::2]))


def _bluetooth(number, props, params):
    """The music profile of a Bluetooth receiver. Its call profile would ruin a tape."""
    music = [p["index"] for p in params.get("EnumProfile", []) if p.get("name", "").startswith("a2dp-sink")]
    for route in params.get("EnumRoute", []):
        profiles = tuple(index for index in music if index in route.get("profiles", ()))
        if route.get("direction") == "Output" and profiles:
            yield Output(
                key=f"{props.get('device.name')}:{route['name']}", bluetooth=True, usb=False,
                name=f"Bluetooth: {props.get('device.description', 'Receiver')}", plugged=None, device=number,
                route=route["index"], ports=tuple(route.get("devices", ())), profiles=profiles)


def outputs(objects=None, virtual=False):
    """Where a deck or a computer could be connected, the likeliest first."""
    objects = _objects() if objects is None else objects
    found, with_routes = [], set()
    for number, (props, params) in objects.items():
        if props.get("media.class") != "Audio/Device":
            continue
        with_routes.add(number)
        if props.get("device.api", "").startswith("bluez"):
            found += _bluetooth(number, props, params)
            continue
        usb = props.get("device.bus") == "usb"
        card = props.get("device.description", "Sound card") if usb else "Built-in"
        for route in params.get("EnumRoute", []):
            kind = _route_facts(route).get("port.type", "")
            if route.get("direction") != "Output" or kind in UNSUITABLE:
                continue
            found.append(Output(
                key=f"{props.get('device.name')}:{route['name']}", name=f"{card}: {route['description']}", usb=usb,
                plugged={"yes": True, "no": False}.get(route.get("available")), device=number,
                route=route["index"], ports=tuple(route.get("devices", ())), profiles=tuple(route.get("profiles", ()))))
        if not params.get("EnumRoute"):
            with_routes.discard(number)
    for props, _params in objects.values():
        if props.get("media.class") != "Audio/Sink" or props.get("device.id") in with_routes:
            continue
        if props.get("device.api") == "alsa" or virtual:
            name = props.get("node.name", "")
            found.append(Output(key=name, name=props.get("node.description") or name, plugged=None, node=name,
                                usb=objects.get(props.get("device.id"), ({}, {}))[0].get("device.bus") == "usb"))
    return sorted(found, key=lambda o: (o.plugged is False, o.bluetooth, not o.usb))


def find(wanted, choices):
    """An output by its number in the list, its key, or part of its name."""
    if not choices:
        raise TapeError("No headphone, line or Bluetooth output was found.")
    if wanted is None:
        return choices[0]
    if wanted.isdigit() and 1 <= int(wanted) <= len(choices):
        return choices[int(wanted) - 1]
    matches = [o for o in choices if wanted == o.key] or [o for o in choices if wanted.lower() in o.name.lower()]
    if len(matches) != 1:
        raise TapeError(f"{'More than one' if matches else 'No'} output matches \"{wanted}\"; "
                        "'tapeforge outputs' lists them.")
    return matches[0]


def _set(number, what, **values):
    _run("pw-cli", "set-param", str(number), what, json.dumps(values | {"save": False}))


def _until(look, problem, seconds=10):
    end = time.monotonic() + seconds
    while not (seen := look()):
        if time.monotonic() > end:
            raise TapeError(problem)
        time.sleep(0.1)
    return seen


def _active_route(output, objects):
    for route in objects[output.device][1].get("Route", []):
        if route.get("direction") == "Output" and route.get("device") in output.ports:
            return route
    return None


def _volumes(props):
    return {"mute": props.get("mute", False), "channelVolumes": props["channelVolumes"]}


@contextlib.contextmanager
def _undo_steps():
    """Collect ways to put things back, and take them all, newest first."""
    steps = []
    try:
        yield steps
    finally:
        for step in reversed(steps):
            with contextlib.suppress(TapeError):  # the card may have been unplugged
                step()


@contextlib.contextmanager
def ready(output, level=True):
    """Switch an output on, at 0 dB if level is set, and give its sink's serial number."""
    objects = _objects()
    with _undo_steps() as undo:
        if output.node:
            number, props, params = next(
                ((n, p, q) for n, (p, q) in objects.items() if p.get("node.name") == output.node), (None, {}, {}))
            if number is None:
                raise TapeError(f"{output.name} is no longer there.")
            if level:
                before = _volumes(params["Props"][0])
                undo.append(lambda: _set(number, "Props", **before))
                _set(number, "Props", mute=False, channelVolumes=[1.0] * len(before["channelVolumes"]))
            yield props["object.serial"]
            return

        now = next((o for o in outputs(objects) if o.key == output.key), None)
        if now is None:
            raise TapeError(f"{output.name} is no longer there.")
        output = now
        if output.plugged is False:
            raise TapeError(f"Nothing is plugged into {output.name}.")
        device = output.device
        profile = objects[device][1]["Profile"][0]["index"]
        if output.profiles and profile not in output.profiles:
            undo.append(lambda: _set(device, "Profile", index=profile))
            _set(device, "Profile", index=output.profiles[0])

        def sink():
            nonlocal objects
            objects = _objects()
            return next((p for p, _ in objects.values() if p.get("media.class") == "Audio/Sink"
                         and p.get("device.id") == device and p.get("card.profile.device") in output.ports), None)

        props = _until(sink, f"{output.name} did not switch on.")
        port = props["card.profile.device"]
        before = _active_route(output, objects)
        if before is None or before["index"] != output.route:
            if before:
                undo.append(lambda: _set(device, "Route", index=before["index"], device=port,
                                         props=_volumes(before["props"])))
            _set(device, "Route", index=output.route, device=port)

        def active():
            route = _active_route(output, _objects())
            return route if route and route["index"] == output.route else None

        route = _until(active, f"{output.name} could not be selected.")
        if level:
            old = _volumes(route["props"])
            undo.append(lambda: _set(device, "Route", index=output.route, device=port, props=old))
            # The base volume is 0 dB. Above it, some cards only add noise and distortion.
            unity = route["props"].get("volumeBase") or 1.0
            _set(device, "Route", index=output.route, device=port,
                 props={"mute": False, "channelVolumes": [unity] * len(old["channelVolumes"])})
        yield props["object.serial"]


# If the card is unplugged, stop, and do not carry on through the speakers.
STREAM = json.dumps({"node.dont-reconnect": True, "node.dont-fallback": True, "state.restore-props": False,
                     "media.name": "Tape"})


def play_wav(path, output, progress=None, level=True):
    with wave.open(str(path)) as wav:
        total = wav.getnframes() / wav.getframerate()
    with ready(output, level) as serial:
        try:
            player = subprocess.Popen(["pw-play", "--target", str(serial), "--volume", "1.0", "-P", STREAM, str(path)],
                                      stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        except FileNotFoundError as error:
            raise TapeError("Playing needs PipeWire's pw-play command, which is not installed.") from error
        try:
            start = time.monotonic()
            while player.poll() is None:
                played = time.monotonic() - start
                if played > total + 10:
                    raise TapeError("The sound card stopped taking the recording.")
                if progress:
                    progress(min(played / total, 1))
                time.sleep(0.05)
            played = time.monotonic() - start
            if player.returncode or played < total - 1:
                raise TapeError(f"Playing stopped early. {player.stderr.read().strip()}".strip())
        finally:
            player.terminate()
            player.wait()
            player.stderr.close()


def play(tape, output, recording=None, progress=None, level=True, started=None):
    """Play a tape. started is called once the recording is made and about to begin."""
    recording = replace(recording or Recording(), rate=RATE)
    if level:
        recording = replace(recording, volume=BEST_VOLUME)
    with tempfile.TemporaryDirectory(prefix="tapeforge-") as folder:
        path = Path(folder) / "tape.wav"
        write(tape, path, recording, lambda _done: progress and progress(0))
        if started:
            started()
        play_wav(path, output, progress, level)


def level_tone(tape):
    """A steady tone as loud as the tape, and the pitch of most of it, to set the deck's meters by."""
    pulses = sorted(tape.durations[tape.levels != 0])
    pulse = float(pulses[len(pulses) // 2])
    signal = Signal()
    signal.tone(pulse, int(TONE_SECONDS / pulse))
    durations, levels = signal.finish()
    return replace(tape, title="Level tone", durations=durations, levels=levels, blocks=[], notes=[])
