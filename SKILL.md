---
name: ai-short-drama-maker
description: Make an AI short drama series, one finished vertical episode at a time, with the same characters in every episode. Use when someone wants a story, a novel or a script turned into short drama, micro drama or vertical drama episodes, or wants the next episode of their series. They read each episode's script and say yes before anything is filmed.
license: MIT
compatibility: Python 3.9 or newer, internet access, and a loopling API key in LOOPLING_API_KEY.
---

# AI short drama maker

`drama.py`, beside this file, makes a series one episode at a time through the loopling film API. Run it from the person's own folder, by its full path: `series.json`, the scripts and the finished episodes are kept where you run it.

1. **Write `series.json`** in their folder, in the form of the one beside this file. Put their own words in it; a script goes in whole, dialogue included. Ask only what you cannot decide: who the people are, and what happens in episode 1.
2. **Say the price.** `python3 drama.py cost`. It is at 1080p; `"resolution": "720p"` in `series.json` costs a third less.
3. **Get the script.** `python3 drama.py script 1` charges nothing. Show them the whole script, from `series/01.script.txt`.
4. **Pass on their notes.** `python3 drama.py change 1 "their note, in their words"` charges nothing.
5. **Film only on their yes** to this episode, at the price its script gives. `python3 drama.py film 1 --yes` charges their loopling balance and saves `series/01.mp4`.
6. **Go on.** `python3 drama.py script 2` goes on from episode 1: the same people, places, look and sound. It needs episode 1 filmed, or being filmed.

Run `script` and `film` in the background: they return when the studio is done. Cut off, run the same command again; nothing is made or charged twice. `python3 drama.py status` says where every episode stands.

The key is in `LOOPLING_API_KEY`. Never print it and never write it to a file. Without one, send the person to https://loopling.ai/developers/keys: a key needs one top-up, from $10.

What every field of `series.json` takes is in [README.md](README.md#your-series-in-one-file).
