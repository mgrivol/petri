# Where the researcher can help

`petri` assists a researcher who counts colonies; it does not replace them. They know things about a plate that no photograph shows. This file lists every place where that knowledge could improve the result, in the order of the steps in `src/petri/detection/`.

It is a map, not a plan: listing a place does not mean it will be built. Update it in the same change whenever a step, or what the researcher can do, changes. [AGENTS.md](../AGENTS.md) has the rule.

Each place keeps its number, so that it can be referred to. A new one takes the next free number, whatever its table, and the number of a removed one is not used again.

**Today** says what the app allows now:

- **Yes**: the researcher can give this input, and the app uses it.
- **Partly**: there is a workaround, or the input is saved but not fully used.
- **No**: there is no way to give it.

## Before detection

| # | Place | What the researcher knows | What it would improve | Today |
| --- | --- | --- | --- | --- |
| 1 | Photograph quality | Whether glare, blur or a lid spoils it | Take it again instead of correcting a bad count | No |
| 2 | Countable plate | Whether the plate is overgrown | No number where a number means nothing | No |
| 3 | Experiment | Species, medium, incubation, expected look and rough number of colonies | Suitable sizes and colors, and a warning for a surprising total | No |
| 4 | Batch | Which photographs share the same setup | Give the same answers once, not for each photograph. This includes 6, 9 and 10 | No: each photograph starts from the defaults |

## Dish and plate (`dish`, `plate`)

| # | Place | What the researcher knows | What it would improve | Today |
| --- | --- | --- | --- | --- |
| 5 | Dish outline | Where the dish is | Every later step depends on it | Yes: drag the outline at any time, or have the dish found again. The markers inside it stay |
| 6 | Usable agar | Where the rim ends and the agar begins | Colonies near the edge. Unless told otherwise, the app leaves out the outer 3% of the radius | Yes: a slider moves the edge, the same all around, and the count follows |
| 7 | Areas to ignore | Pen marks, labels, bubbles, cracks, glare | Fewer false colonies | No |

## Contrast (`contrast`)

| # | Place | What the researcher knows | What it would improve | Today |
| --- | --- | --- | --- | --- |
| 8 | Agar color | Several spots of bare agar, as the light varies | The estimate of the agar where colonies cover most of an area | Yes: click spots of bare agar. Each one corrects the estimate around it, about a tenth of the dish in each direction |
| 9 | Colony color | The color of the colonies, and whether halos or stained agar belong to them | Without it, any difference from the agar counts alike, lighter or darker | Yes: click colonies of each color, and other colors are ignored. A color that is only stronger or weaker is not told apart, and a halo of the same color still belongs to the colony |

## Candidates (`candidates`)

| # | Place | What the researcher knows | What it would improve | Today |
| --- | --- | --- | --- | --- |
| 10 | Colony size | The smallest and largest plausible colony | False colonies, and clumps counted as one | Partly: two sliders narrow the limits. They cannot go beyond those the model was trained with (`SMALLEST_AREA`, `LARGEST_AREA`) |
| 11 | Missed colony | Where a faint colony is | Grow a region from a click. No later step can recover a colony that was not proposed | Partly: a marker can be added, but it has no edge |
| 12 | Touching colonies | Whether a clump is one colony or several, and where to cut it | Wrong cuts and merges | Partly: only by adding and removing markers |

## Features and scoring (`features`, `scoring`)

| # | Place | What the researcher knows | What it would improve | Today |
| --- | --- | --- | --- | --- |
| 13 | Typical colonies | A few good examples on this plate | Score the other regions by how similar they are | No |
| 14 | Not a colony | Why: contamination, bubble, pen, dust, texture of the table | Reject similar objects, and count contamination separately | Partly: a marker can be removed, but without a reason |
| 15 | Uncertain regions | The answer where the model is unsure | The most doubtful cases, with few questions | No: scores are neither shown nor saved |

## Selection (`selection`)

| # | Place | What the researcher knows | What it would improve | Today |
| --- | --- | --- | --- | --- |
| 16 | Find more or fewer | Whether a missed colony is worse than a false one | The fixed limit for a score (`CUT`) | No |
| 17 | Certain regions | Which regions are surely right or wrong | Count again around them | Partly: corrections are kept when the plate is counted again, but `petri` learns nothing from them |

## Review and training

| # | Place | What the researcher knows | What it would improve | Today |
| --- | --- | --- | --- | --- |
| 18 | Colony edge | Where a colony starts and ends | The mask, and any measurement of size | No: moving a marker even drops its edge |
| 19 | Species | The species or type of each colony | The breakdown the lab wants. Label a few, suggest the rest | No |
| 20 | Checked areas | Which areas, or the whole plate, were checked | Tell "correct" from "not looked at yet" | Partly: the count, the dish and the description of the colonies can each be ticked as checked, and a change ticks them. Not for single areas, and nothing uses the ticks |
| 21 | Corrections as examples | The right answer on the lab's own plates | A model that has learned from the lab's photographs | Partly: corrections of markers are saved, but `tools/train_detector.py` does not use them |

## Asking well

Attention is limited, and answering everything for every photograph could take longer than counting by hand. Ask once for a batch when the answer is the same for all of it, ask about one region only when the detector is unsure, and always offer a default that can be skipped. An idea is worth keeping if it lowers the error of the count or the time the researcher spends on a plate.
