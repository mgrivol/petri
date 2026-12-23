

`petri` is a tool for microbial colony counting from Petri dishes photographs.

It sits in between a fully automatic program and a manual image labeling software.


## Functional requirements

1. **Image acquisition:** upload, drag and drop, image preview, metadata
2. **Preprocessing:** ROI selection, rotation, brightness and contrast adjustments
3. **Processing:** execute external algorithm, display progress and processing status
4. **Inspection:** zoom, pan, toogle annotations, add, remove and reposition markers
5. **Reporting:** final count, annotated image, PDF or MD report, CSV or JSON export

Interface transversal functionalities:

- undo and redo
- keyboard shortcuts
- session saving and restoration
- preservation of the original image
- independent visualization layers
- history of manual corrections
- adjustable marker size, color, and opacity

## Web application 

Everything can run on the same computer, without external servers, cloud services or an internet connection after installation.

The frontend and backend are developed, initially, independently.

```mermaid
flowchart TD
    A["Researcher's browser"]
    B["Frontend · React + TypeScript"]
    C["Interactive image editor"]
    D["FastAPI backend"]
    E["Image processing module"]
    F["Local storage"]
    G["Report generation"]

    A --> B
    B --> C
    B <-->|HTTP API| D
    D --> E
    D --> F
    D --> G
```

### React

React will manage the general interface, application state, user interactions, and communication with the backend.

| Technology | Responsibility |
|---|---|
| React | User interface |
| TypeScript | Type safety |
| Vite | Development environment and build |
| Mantine or Material UI | Buttons, menus, dialogs and layout |
| Zustand | Application state |
| Konva.js or Fabric.js | Interactive image editor |
| FastAPI | Python backend |

### Konva.js

Konva.js is the image interaction library chosen for this project. It supports different manipulation options (such as resizing and rotating) for graphical objects through its `Transformer` component, application-level undo and redo, and image export.

The viewer could be organized into independent layers. Allowing the user to hide annotations, inspect underlying photograph, and restore the annotations without modifying the original image.

| Layer | Contents |
|---|---|
| 0 — Background | Original photograph |
| 1 — Visualization | Image display adjustments |
| 2 — ROI | Editable ellipse |
| 3 — Automatic annotations | Algorithm-generated markers |
| 4 — Manual annotations | User-generated markers |
| 5 — Interaction | Selection handles, cursor and guides |