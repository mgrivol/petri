# petri

`petri` is a small local web application that helps a friend's lab count microbial colonies in photographs of Petri dishes. The photographs stay on the computer.

## What works today

Create a project, import JPEG or PNG photographs, outline the dish, place markers by hand, and finish the count. Edits are saved automatically, finished counts can be corrected later, and the result can be saved as an annotated image or printed. The interface is in English and Brazilian Portuguese.

It has only been run on Linux so far. The lab uses Windows 11.

## What the lab is after

Researchers want to spend less time counting. They would like:

- the total of the colonies they care about, broken down by species;
- a separate count of contamination;
- to see and correct anything counted automatically.

How to get there is open, including how detection works and how people correct it. Nothing here is a commitment. Try things, show them to the lab, and change course.

## Running it

You need [uv](https://docs.astral.sh/uv/) and Node.js 24, for example through [fnm](https://github.com/Schniz/fnm).

```bash
./dev.sh
```

The script installs what is missing, starts the service and the interface, and prints the address to open. Ctrl+C stops both.

Projects are stored in `~/.local/share/petri` on Linux and `%LOCALAPPDATA%\Petri` on Windows. To back them up, close `petri` and copy the `workspace` folder. Set `PETRI_DATA_DIR=.petri-dev` to keep development data separate.

Commands for tests and other development tasks are in [AGENTS.md](AGENTS.md).
