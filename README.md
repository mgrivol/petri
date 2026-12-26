# petri

`petri` is a small application that helps a friend's lab count microbial colonies in photographs of Petri dishes. The photographs stay on the computer.

## What works today

There are two interfaces, both in English and Brazilian Portuguese. Both save every edit automatically.

- **The desktop app** (PySide6) is the new one, meant to replace the web interface. Open a JPEG or PNG photograph, outline the dish, mark colonies by hand and save an annotated image. It follows the language of the system.
- **The web interface** (React) also has projects, finished counts that can be corrected later, notes and printing.

It has only been run on Linux so far. The lab uses Windows 11.

## What the lab is after

Researchers want to spend less time counting. They would like:

- the total of the colonies they care about, broken down by species;
- a separate count of contamination;
- to see and correct anything counted automatically.

How to get there is open, including how detection works and how people correct it. Nothing here is a commitment. Try things, show them to the lab, and change course.

## Running it

The desktop app needs only [uv](https://docs.astral.sh/uv/):

```bash
uv run petri
```

The web interface also needs Node.js 24, for example through [fnm](https://github.com/Schniz/fnm):

```bash
./dev.sh
```

The script installs what is missing, starts the service and the interface, and prints the address to open. Ctrl+C stops both.

Both keep their work in `~/.local/share/petri` on Linux and `%LOCALAPPDATA%\Petri` on Windows. The desktop app lists only the photographs opened in it, which the web interface shows as the project "petri desktop". To back up that work, close `petri` and copy the `workspace` folder. Set `PETRI_DATA_DIR=.petri-dev` to keep development data separate.

Commands for tests and other development tasks are in [AGENTS.md](AGENTS.md).
