"""The tool against a small stand-in for the film API, on this computer: no key, no film, nothing charged.

    python3 -m unittest discover tests
"""

import contextlib
import io
import json
import os
import pathlib
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["DRAMA_POLL_SECONDS"] = "0"

import drama  # noqa: E402

FILM = b"\x00\x00\x00\x18ftypmp42" + b"film" * 500


class Studio:
    """What the API remembers, and what it was sent."""

    def __init__(self):
        self.films, self.keys, self.calls, self.files = {}, {}, [], []
        self.drop_next_create = False  # answer nothing to the next create, though the film was made
        self.balance = 1000.0
        self.leave_out = None
        self.change_ends = "applied"

    def create(self, body, key):
        if key in self.keys:
            film = self.films[self.keys[key][0]]
            return (200, film) if self.keys[key][1] == body else (409, refusal("idempotency_conflict", "This key made another request."))
        if "continues" in body and self.films[body["continues"]]["status"] not in ("making", "delivered"):
            return 409, refusal("film_not_settled", "Its script is not approved.")
        size = body.get("resolution", "1080p")
        film = {
            "id": f"film_{len(self.films) + 1:032x}", "status": "queued", "seconds": body["seconds"], "aspect_ratio": body["aspect_ratio"], "resolution": size, "changes": [],
            "charged_usd": None, "price": {"usd": round(body["seconds"] * {"1080p": 0.45, "720p": 0.30}[size], 2)}, "body": body, "reads": 0,
        }
        self.films[film["id"]], self.keys[key] = film, (film["id"], body)
        return 202, film

    def write(self, film, version):
        film["status"] = "awaiting_approval"
        film["script"] = {
            "version": version, "title": "Ten Minutes to Curtain", "idea": "Nora has ten minutes to become someone else.",
            "shots": [
                {"n": 1, "seconds": 8, "picture": "Nora opens the dressing-room door, slowly. The chair is empty.", "line": "Nora opens the door. The chair is empty."},
                {"n": 2, "seconds": 52, "picture": "Adrian in the doorway, half in shadow.", "speaker": "Adrian", "words": "Put it on."},
            ],
        }

    def read(self, film):
        """Each read moves the film one step on, as time would."""
        film["reads"] += 1
        if film["status"] == "queued":
            film["status"] = "scripting"
        elif film["status"] == "scripting":
            self.write(film, film.get("script", {}).get("version", 0) + 1)
            if film["changes"] and film["changes"][-1]["status"] == "rewrite":
                film["changes"][-1].update(status=self.change_ends, left_out=self.leave_out or [], script_version=film["script"]["version"])
        elif film["status"] == "making":
            shots = film["making"]["shots"]
            for shot in shots:
                if shot["state"] != "filmed":
                    shot["state"] = "filmed"
                    break
            else:
                film.update(status="delivered", charged_usd=film["price"]["usd"], video={"size_bytes": len(FILM)}, lines={"checked": True, "not_as_written": []},
                            shots={"checked": True, "not_as_written": [{"shot": 2, "reason": "extra_person"}]})
        return 200, film


def refusal(code, message):
    return {"error": {"code": code, "message": message}}


class Handler(BaseHTTPRequestHandler):
    studio: Studio

    def log_message(self, *_):
        pass

    def answer(self, status, body, **headers):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(status)
        for name, value in headers.items():
            self.send_header(name.replace("_", "-"), value)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def handle_one(self, method):
        studio, path = self.studio, self.path
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        studio.calls.append((method, path, self.headers.get("Authorization"), raw))
        if path == "/signed/episode.mp4":
            return self.answer(200, FILM)
        if self.headers.get("Authorization") != "Bearer lpl_test":
            return self.answer(401, refusal("invalid_api_key", "The API key is not valid."))
        if path == "/v1/files":
            studio.files.append(raw)
            return self.answer(201, {"id": "file_photo"})
        body = json.loads(raw) if raw else None
        if path == "/v1/films":
            status, film = studio.create(body, self.headers["Idempotency-Key"])
            if studio.drop_next_create:
                studio.drop_next_create = False
                self.close_connection = True
                return self.connection.close()
            return self.answer(status, film)
        _, _, _, film_id, *rest = path.split("/")
        film = studio.films[film_id]
        if rest == ["content"]:
            return self.answer(302, b"", Location=f"http://127.0.0.1:{self.server.server_port}/signed/episode.mp4")
        if rest == ["changes"]:
            film["status"] = "scripting"
            film["changes"].append({"status": "rewrite", "notes": body["notes"], "left_out": [], "script_version": None})
            return self.answer(200, film)
        if rest == ["cancel"]:
            film["status"] = "cancelled"
            return self.answer(200, film)
        if rest == ["approve"]:
            if body["script_version"] != film["script"]["version"]:
                return self.answer(409, refusal("script_version_stale", "The script is at another version."))
            if film["price"]["usd"] > studio.balance:
                return self.answer(402, refusal("insufficient_ink", "This film is $27.00, and your balance is $5.00."))
            film.update(status="making", making={"watch_url": "https://film.loopling.ai/abc", "now": "Filming shot 1.", "shots": [{"n": 1, "state": "to_come"}, {"n": 2, "state": "to_come"}]})
            return self.answer(200, film)
        return self.answer(*studio.read(film))

    def do_GET(self):
        self.handle_one("GET")

    def do_POST(self):
        self.handle_one("POST")


class DramaTest(unittest.TestCase):
    def setUp(self):
        self.studio = Studio()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), type("Bound", (Handler,), {"studio": self.studio}))
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = pathlib.Path(folder.name)
        self.file = self.folder / "series.json"
        self.file.write_text((ROOT / "series.json").read_text(encoding="utf-8"), encoding="utf-8")
        for each in (
            mock.patch.object(drama, "API", f"http://127.0.0.1:{self.server.server_port}/v1"),
            mock.patch.object(drama.time, "sleep"),
            mock.patch.dict(os.environ, {"LOOPLING_API_KEY": "lpl_test"}),
        ):
            each.start()
            self.addCleanup(each.stop)

    def run_it(self, *words):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = drama.main(["--series", str(self.file), *words])
        return code, out.getvalue(), err.getvalue()

    def edit(self, **what):
        series = json.loads(self.file.read_text(encoding="utf-8"))
        series.update(what)
        self.file.write_text(json.dumps(series), encoding="utf-8")

    def film_list(self):
        return list(self.studio.films.values())

    def test_two_episodes_from_script_to_film(self):
        code, out, err = self.run_it("script", "1")
        self.assertEqual((code, err), (0, ""))
        self.assertIn("The Understudy, episode 1: Ten Minutes to Curtain", out)
        self.assertIn("60 s · 9:16 · 1080p · $27.00", out)
        self.assertIn("  1  0:00  Nora opens the door. The chair is empty.", out)
        self.assertIn('Adrian: "Put it on."', out)
        whole = (self.folder / "series" / "01.script.txt").read_text(encoding="utf-8")
        self.assertIn("Nora opens the dressing-room door, slowly. The chair is empty.", whole)
        first = self.film_list()[0]
        self.assertEqual((first["status"], first["charged_usd"], first["body"]["max_price_usd"]), ("awaiting_approval", None, 0))
        self.assertNotIn("continues", first["body"])
        self.assertIn("- Nora: 26, the understudy.", first["body"]["brief"])
        self.assertNotIn("Vivian: 38", first["body"]["brief"])  # she appears in episode 3

        code, out, err = self.run_it("film", "1", "--yes")
        self.assertEqual((code, err), (0, ""))
        self.assertIn("Watch it being made: https://film.loopling.ai/abc", out)
        self.assertIn("1 of 2 shots filmed. Filming shot 1.", out)
        self.assertIn("Not as written, shot 2: extra person.", out)
        self.assertIn("script 2", out)
        self.assertEqual((self.folder / "series" / "01.mp4").read_bytes(), FILM)

        self.assertEqual(self.run_it("script", "2")[0], 0)
        self.assertEqual(self.film_list()[1]["body"]["continues"], first["id"])
        code, out, _ = self.run_it("status")
        self.assertRegex(out, r"Episode  1   delivered +\$ +27\.00 +.*01\.mp4")
        self.assertRegex(out, r"Episode  2   script to read")
        self.assertRegex(out, r"Episode  3   not started")

    def test_the_key_never_goes_to_the_address_the_film_is_stored_at(self):
        self.run_it("script", "1")
        self.run_it("film", "1", "--yes")
        stored = [auth for _, path, auth, _ in self.studio.calls if path.startswith("/signed/")]
        self.assertEqual(stored, [None])

    def test_a_script_asked_for_twice_is_one_film(self):
        self.studio.drop_next_create = True  # the film was made, but its answer was lost on the way
        self.assertEqual(self.run_it("script", "1")[0], 0)
        self.assertEqual(self.run_it("script", "1")[0], 0)
        self.assertEqual(len(self.studio.films), 1)

    def test_a_note_rewrites_the_script_and_what_was_left_out_is_said(self):
        self.run_it("script", "1")
        self.studio.leave_out = [{"note": "Make it pop", "message": "The studio could not tell what to change."}]
        code, out, _ = self.run_it("change", "1", "Make it pop")
        self.assertEqual(code, 0)
        self.assertIn("Left out: Make it pop\nThe studio could not tell what to change.", out)
        self.assertEqual(json.loads(self.file.with_suffix(".state.json").read_text())["episodes"]["1"]["read"], 2)

    def test_a_note_cut_off_before_its_answer_is_sent_once(self):
        self.run_it("script", "1")
        film = self.film_list()[0]
        with mock.patch.object(drama.Drama, "wait", side_effect=KeyboardInterrupt):
            self.assertEqual(self.run_it("change", "1", "Slower")[0], 130)
        self.assertEqual(self.run_it("change", "1", "Slower")[0], 0)
        self.assertEqual(len(film["changes"]), 1)
        self.run_it("change", "1", "Slower")  # asked again after reading: slower still
        self.assertEqual(len(film["changes"]), 2)

    def test_a_note_that_never_arrived_can_be_sent_again(self):
        self.run_it("script", "1")
        self.studio.change_ends = "refused"
        self.assertIn("The note did not reach the studio", self.run_it("change", "1", "Slower")[1])
        self.run_it("change", "1", "Slower")
        self.assertEqual(len(self.film_list()[0]["changes"]), 2)

    def test_an_episode_being_filmed_takes_no_note_on_its_script(self):
        self.run_it("script", "1")
        self.run_it("film", "1", "--yes")
        code, _, err = self.run_it("change", "1", "Slower")
        self.assertEqual(code, 1)
        self.assertIn("Episode 1 is filmed.", err)
        self.film_list()[0]["status"] = "making"
        with mock.patch.object(Studio, "read", lambda self, film: (200, film)):
            self.assertIn("Episode 1 is being filmed.", self.run_it("change", "1", "Slower")[2])

    def test_a_download_that_breaks_off_leaves_no_half_episode(self):
        self.run_it("script", "1")
        with mock.patch.object(drama.urllib.request, "urlopen", side_effect=OSError("cut")):
            code, _, err = self.run_it("film", "1", "--yes")
        self.assertEqual(code, 1)
        self.assertIn("The download broke off.", err)
        self.assertFalse((self.folder / "series" / "01.mp4").exists())
        self.assertEqual(self.run_it("film", "1")[0], 0)  # filmed already: only fetched, nothing asked
        self.assertEqual((self.folder / "series" / "01.mp4").read_bytes(), FILM)

    def test_only_the_script_that_was_read_is_filmed(self):
        code, _, err = self.run_it("film", "1", "--yes")
        self.assertEqual(code, 1)
        self.assertIn("Read the script first", err)
        self.run_it("script", "1")
        self.studio.write(self.film_list()[0], 2)  # rewritten somewhere else
        code, _, err = self.run_it("film", "1", "--yes")
        self.assertIn("The script has changed since you read it", err)
        self.assertEqual(self.film_list()[0]["status"], "awaiting_approval")

    def test_nothing_is_filmed_without_a_yes(self):
        self.run_it("script", "1")
        with mock.patch.object(sys, "stdin", io.StringIO("")):
            code, _, err = self.run_it("film", "1")
        self.assertEqual((code, err.strip()), (1, "Episode 1 costs $27.00. Add --yes to film it."))
        self.assertEqual(self.film_list()[0]["status"], "awaiting_approval")

    def test_an_episode_waits_for_the_one_before_it(self):
        code, _, err = self.run_it("script", "2")
        self.assertEqual(code, 1)
        self.assertIn("Episode 1 comes first", err)
        self.assertEqual(self.studio.films, {})

    def test_again_turns_the_old_script_down_and_starts_over(self):
        self.run_it("script", "1")
        self.assertEqual(self.run_it("script", "1", "--again")[0], 0)
        self.assertEqual([f["status"] for f in self.film_list()], ["cancelled", "awaiting_approval"])

    def test_a_balance_too_small_says_so_and_films_nothing(self):
        self.run_it("script", "1")
        self.studio.balance = 5
        code, _, err = self.run_it("film", "1", "--yes")
        self.assertEqual(code, 1)
        self.assertIn("your balance is $5.00", err)
        self.assertIn(drama.BILLING, err)

    def test_a_photo_goes_with_the_first_episode_of_the_person(self):
        (self.folder / "nora.jpg").write_bytes(b"\xff\xd8\xffphoto")
        self.edit(people=[
            {"name": "Nora", "who": "The understudy.", "photo": "nora.jpg"},
            {"name": "Vivian", "who": "The star.", "photo": "https://example.com/vivian.jpg", "from": 2},
        ])
        self.run_it("script", "1")
        self.assertEqual(self.film_list()[0]["body"]["references"], [{"url": "file_photo", "note": "What Nora looks like.", "person": "Nora"}])
        self.assertIn(b"\xff\xd8\xffphoto", self.studio.files[0])
        self.assertNotIn(b"nora.jpg", self.studio.files[0])
        self.run_it("film", "1", "--yes")
        self.run_it("script", "2")
        self.assertEqual([r["person"] for r in self.film_list()[1]["body"]["references"]], ["Vivian"])

    def test_the_next_command_is_said_the_way_this_one_was_typed(self):
        with mock.patch.object(sys, "argv", ["/home/me/.claude/skills/ai-short-drama-maker/drama.py"]):
            out = self.run_it("script", "1")[1]
        self.assertIn("Film it:    python3 /home/me/.claude/skills/ai-short-drama-maker/drama.py film 1", out)

    def test_the_skill_has_the_name_and_the_description_an_agent_finds_it_by(self):
        head = (ROOT / "SKILL.md").read_text(encoding="utf-8").split("---")[1]
        fields = dict(line.split(": ", 1) for line in head.strip().splitlines())
        self.assertEqual(fields["name"], "ai-short-drama-maker")
        self.assertLessEqual(len(fields["description"]), 1024)
        self.assertLessEqual(len(fields["compatibility"]), 500)

    def test_what_the_series_costs(self):
        code, out, _ = self.run_it("cost")
        self.assertEqual(code, 0)
        self.assertRegex(out, r"Episode  1     60 s   \$ +27\.00")
        self.assertRegex(out, r"The series    180 s   \$ +81\.00   at 1080p")

    def test_a_series_at_720p_is_priced_and_ordered_at_720p(self):
        self.edit(resolution="720p")
        self.assertRegex(self.run_it("cost")[1], r"The series    180 s   \$ +54\.00   at 720p")
        self.assertIn("60 s · 9:16 · 720p · $18.00", self.run_it("script", "1")[1])
        self.assertEqual(self.film_list()[0]["body"]["resolution"], "720p")

    def test_a_series_that_names_no_size_sends_none(self):  # the request of an older copy of this tool, so its key still holds
        self.run_it("script", "1")
        self.assertNotIn("resolution", self.film_list()[0]["body"])

    def test_a_mistake_in_the_series_is_named(self):
        for what, words in (
            ({"seconds": 5}, "seconds has to be a whole number from 15 to 900"),
            ({"aspect_ratio": "2:3"}, "aspect_ratio has to be one of"),
            ({"resolution": "4K"}, "resolution has to be one of 1080p, 720p"),
            ({"resolution": ["720p"]}, "resolution has to be one of 1080p, 720p"),
            ({"resolution": "720p", "aspect_ratio": "21:9"}, "21:9 is made at 1080p only"),
            ({"episodes": []}, "has no episodes yet"),
            ({"episodes": "all of it"}, "episodes has to be a list"),
            ({"title": ""}, "title has to be text"),
            ({"people": [{"name": "Nora"}]}, "Nora, who has to be text"),
        ):
            with self.subTest(words):
                self.file.write_text((ROOT / "series.json").read_text(encoding="utf-8"), encoding="utf-8")
                self.edit(**what)
                code, _, err = self.run_it("cost")
                self.assertEqual(code, 1)
                self.assertIn(words, err)

    def test_no_key_and_a_wrong_key(self):
        with mock.patch.dict(os.environ, {"LOOPLING_API_KEY": ""}):
            self.assertIn("Set LOOPLING_API_KEY first", self.run_it("script", "1")[2])
        with mock.patch.dict(os.environ, {"LOOPLING_API_KEY": "lpl_wrong"}):
            self.assertIn("The API key is not valid.", self.run_it("script", "1")[2])


if __name__ == "__main__":
    unittest.main()
