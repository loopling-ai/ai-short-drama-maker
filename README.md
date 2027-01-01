# AI Short Drama Maker

**You write the series. It comes back as finished episodes.**

An AI short drama and microdrama maker for your coding agent, or your terminal. One file holds the series. You read an episode's script, say yes, and get the finished vertical video: every shot, the voices, the score and the edit, with the same characters in every episode.

An AI short drama episode of 60 seconds costs $18 at 720p or $27 at 1080p, all of that included. One of 90 seconds is $27 or $40.50.

[Get a key](https://loopling.ai/developers/keys) · [Films made with loopling](https://loopling.ai/community) · [The film API](https://loopling.ai/developers/docs/films) · [中文](README.zh-CN.md)

## Make an episode

A key needs one top-up, from $10. Scripts cost nothing.

```bash
export LOOPLING_API_KEY="lpl_…"
```

### With your agent

Add the skill to Claude Code, Codex, Cursor or any agent that takes skills, and say: *Make episode 1 of my series.* It shows you the script, and films nothing before your yes.

```bash
npx skills add loopling-ai/ai-short-drama-maker
```

No key? Add [loopling's MCP server](https://github.com/loopling-ai/video-generation-mcp) to Claude, Claude Code, Codex or Cursor, sign in, and ask for an episode in the chat. The next one can go on from it, with the same people.

### By hand

Python 3.9 or newer, nothing to install.

```bash
git clone https://github.com/loopling-ai/ai-short-drama-maker
cd ai-short-drama-maker
```

Write episode 1's script, and read it:

```bash
python3 drama.py script 1
```

Film it, and save it as `series/01.mp4`:

```bash
python3 drama.py film 1
```

Go on from episode 1, with the same people:

```bash
python3 drama.py script 2
```

## Your series in one file

`series.json` holds the whole series. The one here is an example; write yours over it.

```json
{
  "title": "The Understudy",
  "about": "A vertical drama in English. One small theatre, one night. Every episode ends on a line that needs an answer.",
  "seconds": 60,
  "aspect_ratio": "9:16",
  "people": [
    { "name": "Nora", "who": "26, the understudy. Dark bob, grey rehearsal sweater." },
    { "name": "Vivian", "who": "38, the star. Long copper hair, pale silk blouse.", "from": 3 }
  ],
  "episodes": [
    "Ten minutes to curtain, and Vivian's dressing room is empty. Nora finds the red coat and a note in its pocket.",
    "Nora plays the whole part without a slip. At the last line she stops. In row F a man stands up and says it for her."
  ]
}
```

- **`episodes`**: the whole script of each one, dialogue included, or what happens in it, in your own words.
- **`people`**: a name and who they are. Add a `photo`, a file beside `series.json` or an `https://` address, to give someone a face. `from` is the episode they first appear in.
- **`about`**: the world, the look, the language, whatever is true of every episode.
- **`seconds`**: 15 to 900 for each episode. One episode can have its own: `{ "story": "…", "seconds": 90 }`.
- **`resolution`**: `1080p` when you leave it out. `720p` costs a third less.

## Read the script first

`python3 drama.py script 1` shows you every shot and every line before anything is filmed:

```text
The Understudy, episode 1: Ten Minutes to Curtain
60 s · 9:16 · 1080p · $27.00

The star is gone, and Nora has ten minutes to become her.

  1  0:00  Nora opens the dressing-room door. The chair is empty.
  2  0:07  A red coat over the chair. Her hand finds a note in the pocket.
           Nora: "Say every word but the last."
  3  0:15  Adrian in the doorway. He sees the coat in her hands.
           Adrian: "Where is she?"
  4  0:21  Nora holds up the note. He doesn't read it.
           Adrian: "Put it on."
  …
```

Want it another way? Say so, and it is written again at no charge:

```bash
python3 drama.py change 1 "Nora finds the note before she sees the coat"
```

When you film it, you get the script you read. If it changed in between, nothing starts.

## What an AI short drama episode costs

$0.30 a second of finished episode at 720p, $0.45 at 1080p: script, shots, voices, score and edit.

| One episode | Price | 10 episodes | 30 episodes | 60 episodes |
| --- | ---: | ---: | ---: | ---: |
| 60 seconds, 720p | $18 | $180 | $540 | $1,080 |
| 60 seconds, 1080p | $27 | $270 | $810 | $1,620 |
| 90 seconds, 720p | $27 | $270 | $810 | $1,620 |
| 90 seconds, 1080p | $40.50 | $405 | $1,215 | $2,430 |
| 2 minutes, 720p | $36 | $360 | $1,080 | $2,160 |
| 2 minutes, 1080p | $54 | $540 | $1,620 | $3,240 |
| 3 minutes, 720p | $54 | $540 | $1,620 | $3,240 |
| 3 minutes, 1080p | $81 | $810 | $2,430 | $4,860 |

A script you turn down costs nothing, and neither does an episode that fails. `python3 drama.py cost` adds up your own series. A whole season, worked through: [AI short drama cost per episode](https://loopling.ai/guides/ai-short-drama-cost).

## Questions

### What does an AI microdrama cost to make?

$27 at 720p or $40.50 at 1080p for a 90-second vertical drama episode, and $1,620 or $2,430 for a season of sixty. What AI studios ask, and what the same series costs filmed with actors: [microdrama production cost](https://loopling.ai/guides/microdrama-production-cost).

### Is there an API that makes short drama episodes from a script?

Yes. Send the script to [`POST /v1/films`](https://loopling.ai/developers/docs/films), and one finished episode comes back: its shots, voices, score and edit in one file. An episode of 60 seconds costs $18 at 720p or $27 at 1080p.

### How do the characters stay the same in every episode?

Each episode goes on from the one before it. The studio is handed that episode's people, places, look, sound and finished cut, and keeps to them. In the API it is one field, [`continues`](https://loopling.ai/developers/docs/films#sec-continues). Without code: [AI short drama maker: the same faces, every episode](https://loopling.ai/guides/ai-short-drama-maker).

### Can I use my own script?

Yes. Put the whole script in the episode, dialogue included. Everything the studio is told about one episode can run to 64,000 characters.

### Can I change an episode after it is filmed?

Yes. The cut, captions, music and voices change at no charge. A shot filmed again is paid by the second, priced before it is made. [Ask for changes](https://loopling.ai/developers/docs/films#sec-changes).

### How long can an episode be, and in what shape?

15 seconds to 15 minutes, at 720p or 1080p. Vertical, `9:16`, unless you say otherwise; also `16:9`, `4:3`, `3:4` and `1:1`, and `21:9` at 1080p.

### Do I get the single shots too?

Yes, for episodes up to 5 minutes: every shot as its own MP4, to cut in your own editor. [Download each shot](https://loopling.ai/developers/docs/films#sec-footage).

### What if a command is cut off?

Run it again. It picks up where it stood, and nothing is made or charged twice.

## One film, or single clips

One film from your script or a brief: [ai-film-generator-api](https://github.com/loopling-ai/ai-film-generator-api). Single clips by the second, on the same key: [seedance-api](https://github.com/loopling-ai/seedance-api).

MIT license.
