# petri

`petri` is a small application that helps a friend's lab count microbial colonies in photographs of Petri dishes. The photographs stay on the computer.

**The goal is a tool that assists the researcher, not a new or better method for counting colonies automatically.** It should automate as much as possible, and make it easy for the researcher to correct and fine-tune each step. Their knowledge of the plate is part of the method, not a fallback for when detection fails. Only some of this is built so far: [expert_input.md](docs/expert_input.md) lists where that knowledge can help, and what the app allows today.

## What works today

A desktop application, in English or Brazilian Portuguese. It starts in the language of the system, and the buttons at the top right change it.

Open a JPEG or PNG photograph and `petri` finds the dish. Count the colonies automatically or by hand, correct the markers, and save an annotated image. An automatic count can also be saved as a mask, a black and white image of the colonies. Every edit is saved automatically, and past photographs can be reopened to continue counting.

The first screen lists the photographs in two sections: those to continue with, and those not started yet. The **•••** button on a photograph, or a right click, can reset or remove it. Resetting erases everything saved about it and moves it to the second section. Removing deletes it from `petri`, with everything saved about it, whichever section it is in. The file it was opened from is never changed or deleted.

Before an automatic count, the researcher can describe the plate: how much of the agar is usable, what bare agar and colonies look like, and how small and large a colony can be. All of it is optional, is saved with the photograph, and can be changed to count again.

A diagram at the top always shows the current step: fitting the outline of the dish, describing the plate, or counting colonies. Click a step to go back to it. The markers stay unless the outline changes. After adjusting the outline by hand, **Fit automatically** finds the dish again.

Each step in the diagram has a tick once the researcher has checked it. Changing anything in a step ticks it, and **I checked this step** ticks one that was right as it was, or takes the tick away. What `petri` does on its own never ticks a step, and a new count starts without one.

It has only been run on Linux so far. The lab uses Windows 11.

## How well it counts

**An automatic count is a draft to be checked, not a result.** It was measured on 301 photographs that it was not trained on, from two public datasets. Nothing was described about the plates. Half of the counts are off by no more than the number in the last column:

| Photographs | Marked colonies that are real | Colonies found | Typical error |
| --- | --- | --- | --- |
| AGAR, bright background | 98% | 85% | 1 |
| AGAR, dark background | 97% | 83% | 0 |
| AGAR, vague background | 97% | 83% | 2 |
| AGAR, low resolution | 94% | 91% | 1 |
| AGAR, empty plates | | | 0 |
| Solymosi, species it was not trained on | 80% | 85% | 8 |

- It has never seen a photograph from the lab. Expect it to do worse there until it has.
- The more colonies, the larger the error: typically 8 with 51 to 150 colonies, and 33 with 151 to 300.
- On an overgrown plate the number means nothing, even when it looks reasonable. `petri` does not notice such plates.
- It does not tell species or contamination apart.
- The edges of the colonies, and so the mask, are approximate. Nobody has measured them yet.

The detector learned from [AGAR](https://agar.neurosys.com/), which is licensed for non-commercial use only (CC BY-NC 2.0), and from [Solymosi and Nagy (2023)](https://doi.org/10.6084/m9.figshare.22022540.v3).

## What the lab is after

Researchers want to spend less time counting. They would like:

- the total of the colonies they care about, broken down by species;
- a separate count of contamination;
- to see and correct anything counted automatically.

Only the last one works so far. How to get there is open, including how detection works and how people correct it. Nothing here is a commitment. Try things, show them to the lab, and change course.

## Running it

petri needs only [uv](https://docs.astral.sh/uv/):

```bash
uv run petri
```

It keeps its work in `~/.local/share/petri` on Linux and `%LOCALAPPDATA%\Petri` on Windows. To back it up, close `petri` and copy the `workspace` folder. Set `PETRI_DATA_DIR=.petri-dev` to keep development data separate.

An earlier version had a web interface. Photographs added there are still in the `workspace` folder, but `petri` does not list them.

Commands for tests and other development tasks are in [AGENTS.md](AGENTS.md).
