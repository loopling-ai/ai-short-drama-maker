# For coding agents

This folder makes a short drama series, one episode at a time, through the loopling film API. Everything goes through `drama.py`.

1. **Write the series.** Put the person's own words into `series.json`, in place of the example. Ask only what you cannot decide: who the people are, and what happens in episode 1.
2. **Say the price.** `python3 drama.py cost`.
3. **Get the script.** `python3 drama.py script 1`. It costs nothing. Show them the whole script, from `series/01.script.txt`.
4. **Pass on their notes.** `python3 drama.py change 1 "their note, in their words"`. It costs nothing.
5. **Film only on their yes** to this episode, at the price its script gives: `python3 drama.py film 1 --yes`. This charges their loopling balance.
6. **Go on.** Episode 2 needs episode 1 filmed or being filmed. Then `python3 drama.py script 2`.

Run `script` and `film` in the background: they return when the studio is done. Cut off, run the same command again; nothing is made or charged twice. `python3 drama.py status` says where every episode stands.

The key is in `LOOPLING_API_KEY`. Never print it and never write it to a file.
