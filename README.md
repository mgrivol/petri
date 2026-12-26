# petri

`petri` is a small application that helps a friend's lab count microbial colonies in photographs of Petri dishes. The photographs stay on the computer.

## What works today

A desktop application, in English or Brazilian Portuguese following the language of the system. Open a JPEG or PNG photograph, outline the dish, mark colonies by hand and save an annotated image. Every edit is saved automatically, and past photographs can be reopened to continue counting.

It has only been run on Linux so far. The lab uses Windows 11.

## What the lab is after

Researchers want to spend less time counting. They would like:

- the total of the colonies they care about, broken down by species;
- a separate count of contamination;
- to see and correct anything counted automatically.

How to get there is open, including how detection works and how people correct it. Nothing here is a commitment. Try things, show them to the lab, and change course.

## Running it

petri needs only [uv](https://docs.astral.sh/uv/):

```bash
uv run petri
```

It keeps its work in `~/.local/share/petri` on Linux and `%LOCALAPPDATA%\Petri` on Windows. To back it up, close `petri` and copy the `workspace` folder. Set `PETRI_DATA_DIR=.petri-dev` to keep development data separate.

An earlier version had a web interface. Photographs added there are still in the `workspace` folder, but `petri` does not list them.

Commands for tests and other development tasks are in [AGENTS.md](AGENTS.md).
