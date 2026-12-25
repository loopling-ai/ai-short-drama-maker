#!/usr/bin/env python3
"""AI short drama maker: a series from one file, one episode at a time, the same people in every one.

    python3 drama.py cost                    what every episode costs
    python3 drama.py script 1                have episode 1's script written, and read it; nothing is charged
    python3 drama.py change 1 "your note"    have the script rewritten; nothing is charged
    python3 drama.py film 1                  film the script you read, and save the finished episode
    python3 drama.py status                  where every episode stands

The series is series.json. What was sent is kept in series.state.json, so a command that was cut off can be run again,
and the episodes are saved in series/. Another series is another file: python3 drama.py --series other.json script 1

Needs Python 3.9 or newer and an API key in LOOPLING_API_KEY. There is nothing to install.
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import os
import pathlib
import shlex
import sys
import time
import urllib.error
import urllib.request
import uuid

API = os.environ.get("LOOPLING_API_BASE", "https://loopling.ai/v1").rstrip("/")
DOCS = "https://loopling.ai/developers/docs/films"
KEYS = "https://loopling.ai/developers/keys"
BILLING = "https://loopling.ai/developers/billing"

USD_PER_SECOND = {"1080p": 0.45, "720p": 0.30}  # before any volume discount; the API says the exact price of each episode with its script
SHORTEST, LONGEST = 15, 900  # seconds an episode here may run
FRAMES = ("9:16", "16:9", "21:9", "4:3", "3:4", "1:1")
POLL_SECONDS = float(os.environ.get("DRAMA_POLL_SECONDS", "20"))
TRIES = 5


class Stop(Exception):
    """Something the person has to do or know. Its words are shown as they are."""


class Refused(Stop):
    """The API said no. `code` is its stable reason, the message its own words."""

    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code = status, code


# ---------------------------------------------------------------------------------------------------------- the series


def load_series(path: pathlib.Path) -> dict:
    """The series file, checked: a mistake in it is named before anything is sent."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        raise Stop(f"There is no {path}. Write your series there: series.json in this repository is an example.")
    except json.JSONDecodeError as err:
        raise Stop(f"{path}, line {err.lineno}: {err.msg}. It has to be valid JSON.")
    if not isinstance(raw, dict):
        raise Stop(f"{path} has to be one JSON object, with a title and episodes.")

    def text(holder: dict, field: str, where: str, needed: bool = True) -> str:
        value = holder.get(field, "")
        if not isinstance(value, str) or (needed and not value.strip()):
            raise Stop(f"{path}: {where}{field} has to be text.")
        return value.strip()

    def length(value: object, where: str) -> int:
        if isinstance(value, bool) or not isinstance(value, int) or not SHORTEST <= value <= LONGEST:
            raise Stop(f"{path}: {where}seconds has to be a whole number from {SHORTEST} to {LONGEST}.")
        return value

    seconds = length(raw.get("seconds", 60), "")
    frame = raw.get("aspect_ratio", "9:16")
    if frame not in FRAMES:
        raise Stop(f"{path}: aspect_ratio has to be one of {', '.join(FRAMES)}.")
    size = raw.get("resolution", "1080p")
    if size not in tuple(USD_PER_SECOND):
        raise Stop(f"{path}: resolution has to be one of {', '.join(USD_PER_SECOND)}.")
    if size == "720p" and frame == "21:9":
        raise Stop(f"{path}: 21:9 is made at 1080p only.")

    for field in ("episodes", "people"):
        if not isinstance(raw.get(field, []), list):
            raise Stop(f"{path}: {field} has to be a list.")
    episodes = []
    for n, each in enumerate(raw.get("episodes", []), 1):
        each = {"story": each} if isinstance(each, str) else each
        if not isinstance(each, dict):
            raise Stop(f"{path}: episode {n} has to be text, or an object with a story.")
        where = f"episode {n}, "
        episodes.append({"story": text(each, "story", where), "seconds": length(each.get("seconds", seconds), where)})
    if not episodes:
        raise Stop(f"{path} has no episodes yet. Each one is a line in episodes: what happens in it.")

    people = []
    for each in raw.get("people", []):
        if not isinstance(each, dict):
            raise Stop(f"{path}: each of people has to be an object with a name and who they are.")
        name = text(each, "name", "people, ")
        first = each.get("from", 1)
        if isinstance(first, bool) or not isinstance(first, int) or first < 1:
            raise Stop(f"{path}: {name}, from has to be the number of the episode they first appear in.")
        people.append({"name": name, "who": text(each, "who", f"{name}, "), "photo": text(each, "photo", f"{name}, ", needed=False), "from": first})

    return {"title": text(raw, "title", ""), "about": text(raw, "about", "", needed=False), "aspect_ratio": frame, "resolution": size, "people": people, "episodes": episodes}


def brief(series: dict, n: int) -> str:
    """What the studio is told. Who is in the episode comes first, by the names they had in the episodes before."""
    parts = [f'Episode {n} of the series "{series["title"]}".']
    people = [p for p in series["people"] if p["from"] <= n]
    if people:
        parts.append("The people:\n" + "\n".join(f"- {p['name']}: {p['who']}" for p in people))
    if series["about"]:
        parts.append("The series:\n" + series["about"])
    parts.append("What happens in this episode:\n" + series["episodes"][n - 1]["story"])
    return "\n\n".join(parts)


# ------------------------------------------------------------------------------------------------------------- the API


class _KeepTheKey(urllib.request.HTTPRedirectHandler):
    """A redirect is never followed with the API key: the finished film sits at another address, behind its own link."""

    def redirect_request(self, *_args, **_kwargs):
        return None


_open = urllib.request.build_opener(_KeepTheKey).open


def call(method: str, path: str, body: dict | None = None, key: str | None = None, form: tuple[str, bytes] | None = None) -> dict:
    """One API call. Unanswered, it is sent again under the same key, so nothing is ever made or charged twice."""
    secret = os.environ.get("LOOPLING_API_KEY", "").strip()
    if not secret:
        raise Stop(f"Set LOOPLING_API_KEY first. Make a key at {KEYS}")
    headers = {"Authorization": f"Bearer {secret}", "User-Agent": "ai-short-drama-maker/1.0", "Accept": "application/json"}
    data = None
    if form:
        headers["Content-Type"], data = form
    elif body is not None:
        headers["Content-Type"], data = "application/json", json.dumps(body).encode("utf-8")
    if key:
        headers["Idempotency-Key"] = key

    for left in reversed(range(TRIES)):
        pause = 2.0 ** (TRIES - left)
        try:
            with _open(urllib.request.Request(API + path, data=data, headers=headers, method=method), timeout=120) as answer:
                return json.load(answer)
        except urllib.error.HTTPError as err:
            if err.code == 302:
                return {"location": err.headers["Location"]}
            asked = err.headers.get("Retry-After") or ""
            pause = float(asked) if asked.isdigit() else pause
            try:
                said = json.loads(err.read()).get("error") or {}
            except (ValueError, AttributeError):
                said = {}
            if left and err.code in (429, 500, 502, 503, 504) and pause <= 120:
                time.sleep(pause)
                continue
            raise Refused(err.code, said.get("code", ""), said.get("message") or f"loopling answered {err.code}.")
        except OSError as err:  # no line, no answer, or a certificate this Python cannot check
            why = str(getattr(err, "reason", err))
            if "CERTIFICATE_VERIFY_FAILED" in why:
                raise Stop("This Python has no certificates. On a Mac, open its folder in Applications and run Install Certificates.command.")
            if not left:
                raise Stop(f"No answer from {API}: {why}")
            time.sleep(pause)
    raise Stop(f"No answer from {API}.")


def once(*what: object) -> str:
    """The same key for the same request, today or tomorrow: a call sent twice is done once."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, json.dumps(what, sort_keys=True)))


def photo(person: dict, beside: pathlib.Path) -> dict:
    """A picture of a person, by its address, or uploaded from this computer."""
    where = person["photo"]
    if not where.startswith("https://"):
        file = beside / where
        if not file.is_file():
            raise Stop(f"{person['name']}'s photo is not there: {file}")
        edge = uuid.uuid4().hex
        kind = mimetypes.guess_type(file.name)[0] or "application/octet-stream"
        head = f'--{edge}\r\nContent-Disposition: form-data; name="file"; filename="photo{file.suffix}"\r\nContent-Type: {kind}\r\n\r\n'
        where = call("POST", "/files", form=(f"multipart/form-data; boundary={edge}", head.encode() + file.read_bytes() + f"\r\n--{edge}--\r\n".encode()))["id"]
    return {"url": where, "note": f"What {person['name']} looks like.", "person": person["name"]}


# -------------------------------------------------------------------------------------------------------- the commands


class Drama:
    def __init__(self, path: pathlib.Path):
        if path.suffix != ".json":
            raise Stop(f"The series file has to end in .json: {path}")
        self.path, self.series = path, load_series(path)
        self.state_file, self.folder = path.with_suffix(".state.json"), path.with_suffix("")
        self.state = json.loads(self.state_file.read_text(encoding="utf-8")) if self.state_file.exists() else {"episodes": {}}

    def keep(self, n: int, **what: object) -> None:
        self.state["episodes"].setdefault(str(n), {}).update(what)
        fresh = self.state_file.with_suffix(".new")
        fresh.write_text(json.dumps(self.state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(fresh, self.state_file)

    def kept(self, n: int) -> dict:
        if not 1 <= n <= len(self.series["episodes"]):
            raise Stop(f"{self.path} has {len(self.series['episodes'])} episodes. There is no episode {n}.")
        return self.state["episodes"].get(str(n), {})

    def film_of(self, n: int) -> dict | None:
        film = self.kept(n).get("film")
        return call("GET", f"/films/{film}") if film else None

    def run(self, words: str) -> str:
        """The command as the person would type it."""
        return f"python3 {shlex.quote(sys.argv[0])} " + ("" if self.path.name == "series.json" else f"--series {shlex.quote(str(self.path))} ") + words

    def wait(self, film: dict, over) -> dict:
        """Read the film until `over(film)`, saying each new thing once."""
        said = None
        while not over(film):
            if film["status"] in ("failed", "cancelled"):
                raise Stop(((film.get("error") or {}).get("message") or f"The episode ended: {film['status']}.") + " Nothing was charged." * (not film.get("charged_usd")))
            making = film.get("making") or {}
            shots = making.get("shots") or []
            now = {"queued": "Waiting for the studio.", "scripting": "Writing the script."}.get(film["status"])
            if film.get("held"):
                now = f"Five scripts of yours are waiting for a yes, so this one waits too: {DOCS}#sec-limits"
            if film["status"] == "making":
                now = f"{sum(s['state'] == 'filmed' for s in shots)} of {len(shots)} shots filmed. " if shots else ""
                now += making.get("now") or ("" if shots else "Being filmed.")
            if now and now != said:
                print(now.strip(), flush=True)
                said = now
            time.sleep(POLL_SECONDS)
            film = call("GET", f"/films/{film['id']}")
        return film

    # ---- cost

    def cost(self) -> None:
        total, rate = 0, USD_PER_SECOND[self.series["resolution"]]
        for n, episode in enumerate(self.series["episodes"], 1):
            total += episode["seconds"]
            print(f"Episode {n:>2}   {episode['seconds']:>4} s   ${episode['seconds'] * rate:>9,.2f}")
        print(f"The series   {total:>4} s   ${total * rate:>9,.2f}   at {self.series['resolution']}")

    # ---- script

    def script(self, n: int, again: bool = False) -> None:
        kept, film = self.kept(n), self.film_of(n)
        if film and film["status"] == "making":
            raise Stop(f"Episode {n} is being filmed: {self.run(f'film {n}')} waits for it.")
        if film and film["status"] == "delivered" and not again:
            raise Stop(f"Episode {n} is filmed. {self.run(f'script {n} --again')} starts it over as a new film.")
        if film and (again or film["status"] in ("failed", "cancelled")):
            if film["status"] in ("queued", "scripting", "awaiting_approval"):
                call("POST", f"/films/{film['id']}/cancel", {"max_charge_usd": 0})
            film = None
        if film is None:
            tries = kept.get("tries", 0) + 1
            body = self.order(n)
            film = call("POST", "/films", body, key=once(self.series["title"], n, tries, body))
            self.keep(n, film=film["id"], tries=tries, read=None)
        self.show(n, self.wait(film, lambda f: f["status"] in ("awaiting_approval", "making", "delivered")))

    def order(self, n: int) -> dict:
        body = {
            "brief": brief(self.series, n),
            "seconds": self.series["episodes"][n - 1]["seconds"],
            "aspect_ratio": self.series["aspect_ratio"],
            "max_price_usd": 0,  # the script waits to be read, and nothing is charged until `film` approves it
        }
        if self.series["resolution"] != "1080p":  # unsaid it is 1080p, so an order from before this field keeps its key
            body["resolution"] = self.series["resolution"]
        if n > 1:
            before = self.film_of(n - 1)
            if not before or before["status"] not in ("making", "delivered"):
                raise Stop(f"Episode {n - 1} comes first: read its script and film it, then episode {n} goes on from it.")
            body["continues"] = before["id"]  # the same people, places, look and sound
        photos = [photo(p, self.path.parent) for p in self.series["people"] if p["photo"] and p["from"] == n]
        if photos:
            body["references"] = photos
        return body

    def show(self, n: int, film: dict) -> None:
        script, price = film["script"], (film.get("price") or {}).get("usd")
        top = [f"{self.series['title']}, episode {n}: {script['title']}", f"{film['seconds']} s · {film['aspect_ratio']}" + (f" · {film['resolution']}" if film.get("resolution") else "") + (f" · ${price:,.2f}" if price is not None else ""), "", script.get("idea") or "", ""]
        short, whole, at = [], [], 0
        for shot in script["shots"]:
            stamp = f"{shot['n']:>3}  {int(at) // 60}:{int(at) % 60:02d}  "
            words = [f'{shot.get("speaker") or "Voice"}: "{shot["words"]}"'] if shot.get("words") else []
            for lines, picture in ((short, shot.get("line") or shot["picture"]), (whole, shot["picture"])):
                lines += [stamp + picture] + [" " * len(stamp) + w for w in words]
            at += shot["seconds"]
        self.folder.mkdir(exist_ok=True)
        page = self.folder / f"{n:02d}.script.txt"
        page.write_text("\n".join(top + whole) + "\n", encoding="utf-8")
        self.keep(n, read=script["version"])
        print("\n" + "\n".join(top + short) + f"\n\nIn full: {page}")
        if film["status"] == "awaiting_approval":
            print(f"Change it:  {self.run(f'change {n}')} \"your note\"\nFilm it:    {self.run(f'film {n}')}")

    # ---- change

    def change(self, n: int, note: str) -> None:
        film = self.film_of(n)
        if film is None:
            raise Stop(f"Episode {n} has no script yet: {self.run(f'script {n}')}")
        if film["status"] in ("making", "delivered"):
            raise Stop(f"Episode {n} is {'being ' * (film['status'] == 'making')}filmed. Once it is done, it takes changes too: {DOCS}#sec-changes")
        sent = film.get("changes") or []
        last = sent[-1] if sent else {}
        unread = last.get("status") == "rewrite" or (last.get("status") == "applied" and last["script_version"] != self.kept(n).get("read"))
        if not (unread and last["notes"] == [note]):  # cut off before its answer, the same command only reads what became of the note
            film = call("POST", f"/films/{film['id']}/changes", {"notes": [note]}, key=once(film["id"], len(sent), note))
        film = self.wait(film, lambda f: f["status"] == "awaiting_approval" and f["changes"][-1]["status"] != "rewrite")
        self.show(n, film)
        done = film["changes"][-1]
        for left in done.get("left_out") or []:
            print(f"\nLeft out: {left['note']}\n{left['message']}")
        if done["status"] == "refused":
            print("\n" + ((done.get("error") or {}).get("message") or "The note did not reach the studio. The script is as it was."))
        if done["status"] == "kept_for_film":
            print("\nThe script stays as it is. The studio gets your note with the episode, when it films it.")

    # ---- film

    def film(self, n: int, yes: bool = False) -> None:
        film, read = self.film_of(n), self.kept(n).get("read")
        if film is None or (film["status"] in ("queued", "scripting", "awaiting_approval") and not read):
            raise Stop(f"Read the script first: {self.run(f'script {n}')}")
        if film["status"] == "awaiting_approval":
            if film["script"]["version"] != read:
                raise Stop(f"The script has changed since you read it: {self.run(f'script {n}')}")
            price = f"${film['price']['usd']:,.2f}"
            if not yes:
                if not sys.stdin.isatty():
                    raise Stop(f"Episode {n} costs {price}. Add --yes to film it.")
                try:
                    answer = input(f"Film episode {n}, {film['seconds']} seconds, for {price}? [y/N] ")
                except (EOFError, KeyboardInterrupt):
                    answer = ""
                if answer.strip().lower() not in ("y", "yes"):
                    raise Stop("Not filmed. Nothing was charged.")
            try:
                film = call("POST", f"/films/{film['id']}/approve", {"script_version": read}, key=once(film["id"], "approve", read))
            except Refused as no:
                raise Stop(f"{no}\nAdd funds: {BILLING}" if no.status == 402 else str(no))
        watch = (film.get("making") or {}).get("watch_url")
        if watch and film["status"] == "making":
            print(f"Watch it being made: {watch}")
        film = self.wait(film, lambda f: f["status"] == "delivered")
        saved = self.save(n, film)
        print(f"Saved {saved}")
        for check in ("lines", "shots"):  # what the studio's own last look found and could not put right
            for each in (film.get(check) or {}).get("not_as_written") or []:
                print(f"Not as written, shot {each['shot']}: {each['reason'].replace('_', ' ')}. Ask for it: {DOCS}#sec-changes")
        if n < len(self.series["episodes"]):
            print(f"Next:  {self.run(f'script {n + 1}')}")

    def save(self, n: int, film: dict) -> pathlib.Path:
        """The finished episode, whole or not at all."""
        self.folder.mkdir(exist_ok=True)
        path = self.folder / f"{n:02d}.mp4"
        part = path.with_suffix(".part")
        link = call("GET", f"/films/{film['id']}/content")["location"]
        size = (film.get("video") or {}).get("size_bytes")
        try:
            with urllib.request.urlopen(link, timeout=120) as answer, part.open("wb") as out:  # the link carries its own right; no key goes with it
                while piece := answer.read(1 << 20):
                    out.write(piece)
            whole = size in (None, part.stat().st_size)
        except OSError:
            whole = False
        if not whole:
            raise Stop(f"The download broke off. The episode is safe: {self.run(f'film {n}')} fetches it again.")
        os.replace(part, path)
        return path

    # ---- status

    def status(self) -> None:
        words = {"queued": "waiting for the studio", "scripting": "script being written", "awaiting_approval": "script to read", "making": "being filmed"}
        for n in range(1, len(self.series["episodes"]) + 1):
            film = self.film_of(n)
            stands = "not started" if film is None else words.get(film["status"], film["status"])
            price = ((film or {}).get("price") or {}).get("usd")
            file = self.folder / f"{n:02d}.mp4"
            print((f"Episode {n:>2}   {stands:<24}" + (f"${price:>8,.2f}" if price is not None else " " * 9) + (f"   {file}" if file.exists() else "")).rstrip())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--series", type=pathlib.Path, default=pathlib.Path("series.json"), help="the series file (series.json)")
    commands = parser.add_subparsers(dest="command", required=True, metavar="command")
    commands.add_parser("cost", help="what every episode costs")
    commands.add_parser("status", help="where every episode stands")
    script = commands.add_parser("script", help="have an episode's script written, and read it")
    script.add_argument("episode", type=int)
    script.add_argument("--again", action="store_true", help="start the episode over, from series.json as it is now")
    change = commands.add_parser("change", help="have the script rewritten with your note")
    change.add_argument("episode", type=int)
    change.add_argument("note")
    film = commands.add_parser("film", help="film the script you read, and save the finished episode")
    film.add_argument("episode", type=int)
    film.add_argument("--yes", action="store_true", help="film it at its price without asking")
    asked = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):  # a script in any language prints on any screen
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    try:
        drama = Drama(asked.series)
        if asked.command == "script":
            drama.script(asked.episode, asked.again)
        elif asked.command == "change":
            drama.change(asked.episode, asked.note)
        elif asked.command == "film":
            drama.film(asked.episode, asked.yes)
        else:
            getattr(drama, asked.command)()
    except Stop as stop:
        print(stop, file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nThe studio goes on without this window. Run the same command again to go on waiting.", file=sys.stderr)
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
