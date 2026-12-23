# Open questions and decisions

[petri](../README.md) / `petri/docs/OPEN_QUESTIONS.md`

Questions Q01 through Q13 track project assumptions and decisions. Open items have a working assumption so development can continue. Closed items are recorded in the decision log below.

## Before the first Windows trial

| ID | Question | Suggested owner and evidence | Working assumption |
|---|---|---|---|
| Q01 | Which files reach Windows after normal smartphone transfer? | Researcher supplies unmodified transferred examples from each phone type. Record formats, dimensions, byte sizes and orientation metadata. | Support JPEG and PNG. If routine files arrive as HEIC/HEIF, validate a decoder before the pilot. |
| Q03 | Does one outline cover each routine photograph? | Researchers demonstrate typical and difficult images, including oblique views and clipped rims. Record whether more than one dish appears. | One dish per image. Start with a circle adjustable to an ellipse. Evaluate polygons only if that fails. |
| Q04 | How many markers must remain responsive? | Researchers estimate typical and high counts. Developer compares representative files against the synthetic cases in T11. | Five images per session for testing. No fixed marker or image-count ceiling. |

## Before pilot sign-off

| ID | Question | Suggested owner and evidence | Working assumption |
|---|---|---|---|
| Q05 | When should a plate be recorded as unreviewable? Are specific reason codes or density flags needed? | Researchers classify ambiguous examples and agree on wording and reporting behavior. | Allow an optional reason. Keep the final count absent and impose no numerical cutoff. |
| Q06 | Which report fields and formats are essential? | Researchers review one printout and import a sample CSV into their usual analysis tool. Confirm identifiers, notes, dates, delimiter and consolidated output. | One reviewed count per plate, annotated PNG, browser print, CSV summary and JSON record. |
| Q07 | Which performance limits are acceptable? | Developer and user review T11 results or observed delays if slowdowns appear. | Treat the proposed timing values as informal profiling triggers rather than hard gates. |
| Q10 | Which language and terminology do researchers expect? | Researchers review the controls, simulation warning and report headings. | The English labels in the workflow are draft interaction text. |

## Separate scope decisions

| ID | Question | Evidence required before expanding scope |
|---|---|---|
| Q11 | Are density, concentration, measurements, categories or other outputs required? | A concrete reporting need and agreed definitions from the researchers. Keep the initial output focused on the reviewed count. |
| Q12 | What would justify enabling a real processing module? | A versioned interface, independent evaluation plan, agreed acceptance criteria and demonstrated failure recovery. Simulation results provide no accuracy evidence. |
| Q13 | Would users benefit from polygon editing, bulk tools or a custom renderer? | Repeated outline failures, observed editing bottlenecks or measured rendering cost. Decide each feature independently. |

## How to close an item

Record the question ID, date, decision, responsible person and evidence. Update the affected [requirement](REQUIREMENTS.md), [test case](TEST_PLAN.md) and any changed data or deployment contract in the same change. Move closed items to the log below.

## Decision log

| ID | Date | Decision | Evidence | Affected documents |
|---|---|---|---|---|
| Q00 | 2026-12-23 | Develop on Linux and deliver a local web application to run on Windows 11. | Project platform and audience constraints | [Development](DEVELOPMENT.md), [Windows release](WINDOWS_RELEASE.md) |
| Q02, Q08, Q09 | 2026-12-23 | Relax Windows OS constraints: no locked OS/browser configurations, hardware inventory, admin/standard-user split, formal installer, code signing, or enterprise backup/retention policy. Use a simple portable Windows 11 bundle (or local run) with any modern browser and local user-folder storage. | Project is a lightweight/toy project rather than an enterprise deployment. | [Requirements](REQUIREMENTS.md), [Windows release](WINDOWS_RELEASE.md), [Development](DEVELOPMENT.md), [Test plan](TEST_PLAN.md), [Roadmap](ROADMAP.md), [Tech stack](TECH_STACK.md) |
