"""Finding the dish in a photograph, and the colonies in the dish. No Qt here.

Each step is a module that knows only what the step before it returns:

    dish        photograph             -> the outline of the dish
    plate       photograph, outline    -> the dish, always at the same size
    contrast    plate                  -> how much each pixel differs from the agar
    candidates  contrast               -> regions that may be colonies, some nested
    features    candidates, contrast   -> numbers that describe each region
    scoring     features               -> how much each region looks like one colony
    selection   candidates, scores     -> the regions that are counted

What the researcher knows about the plate (domain/tuning.py) enters at `plate`, `contrast`
and `scoring`. With nothing set, each step works as the model was trained.

`pipeline` is the only module that puts them together, and the only one the rest of
petri uses. To replace a step, change its line there. After changing `plate`,
`contrast`, `candidates` or `features`, train again: see tools/train_detector.py.
"""
