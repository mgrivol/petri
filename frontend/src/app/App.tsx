import { ActionIcon, Alert, Badge, Button, Group, Modal, Text } from "@mantine/core";
import { useEffect, useState, type DragEvent } from "react";
import { Inspector } from "../features/inspector/Inspector";
import { SaveIndicator } from "../features/inspector/SaveIndicator";
import { SourceBadge } from "../features/inspector/SourceBadge";
import { LanguageSwitch } from "../features/language/LanguageSwitch";
import { PlateList } from "../features/plates/PlateList";
import { ProjectPicker } from "../features/projects/ProjectPicker";
import { Toolbar } from "../features/viewer/Toolbar";
import { Viewer } from "../features/viewer/Viewer";
import { useShortcuts } from "../features/viewer/useShortcuts";
import { useDescribe, useMessages } from "../state/languageStore";
import { useProject } from "../state/projectStore";
import { hasPendingEdits, useReview } from "../state/reviewStore";
import { useView } from "../state/viewStore";

export function App() {
  const project = useProject((state) => state.project);
  const start = useProject((state) => state.start);

  useEffect(() => void start(), [start]);
  useEffect(() => {
    const warn = (event: BeforeUnloadEvent) => {
      if (hasPendingEdits()) event.preventDefault();
    };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, []);

  return project ? <Workspace /> : <ProjectPicker />;
}

function Workspace() {
  const t = useMessages();
  const describe = useDescribe();
  const [showPlates, setShowPlates] = useState(true);
  const [showInspector, setShowInspector] = useState(true);
  const [dropping, setDropping] = useState(false);
  const importFiles = useProject((state) => state.importFiles);
  const error = useProject((state) => state.error);
  useShortcuts();

  const dragging = (event: DragEvent) => {
    if (!event.dataTransfer.types.includes("Files")) return;
    event.preventDefault();
    setDropping(true);
  };

  return (
    <div
      className={dropping ? "workspace drop-target" : "workspace"}
      onDragOver={dragging}
      onDragLeave={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setDropping(false);
      }}
      onDrop={(event) => {
        event.preventDefault();
        setDropping(false);
        void importFiles([...event.dataTransfer.files]);
      }}
    >
      <Header
        panels={
          <>
            <PanelToggle
              show={t.header.showPlates}
              hide={t.header.hidePlates}
              shown={showPlates}
              toggle={setShowPlates}
              icon="◧"
            />
            <PanelToggle
              show={t.header.showInspector}
              hide={t.header.hideInspector}
              shown={showInspector}
              toggle={setShowInspector}
              icon="◨"
            />
          </>
        }
      />
      {showPlates && (
        <nav aria-label={t.header.plates}>
          <PlateList />
        </nav>
      )}
      <main>
        {error && (
          <Alert color="red" role="alert">
            {describe(error)}
          </Alert>
        )}
        <Toolbar />
        <Viewer />
      </main>
      {showInspector && (
        <aside aria-label={t.header.inspector}>
          <Inspector />
        </aside>
      )}
      <UnsavedDialog />
    </div>
  );
}

/** Keeps plate, count, source, tool and save state visible when panels are collapsed. */
function Header({ panels }: { panels: React.ReactNode }) {
  const t = useMessages();
  const project = useProject((state) => state.project);
  const closeProject = useProject((state) => state.closeProject);
  const { plate, revision, state } = useReview();
  const tool = useView((view) => view.tool);
  const counting = revision?.source != null;

  return (
    <header>
      <Button variant="subtle" size="compact-sm" onClick={() => void closeProject()}>
        {t.header.projects}
      </Button>
      <div className="header-title">
        <Text fw={600} truncate>
          {project?.name}
          {plate && ` · ${plate.label}`}
        </Text>
      </div>
      {plate && (
        <Group gap="xs" wrap="nowrap">
          {counting && revision.status !== "unreviewable" && (
            <Badge variant="outline" color="dark" tt="none">
              {t.header.count(state.counts.current)}
            </Badge>
          )}
          <SourceBadge source={revision?.source ?? null} />
          <Badge variant="outline" color="gray" tt="none">
            {t.header.tool(t.toolbar.tools[tool])}
          </Badge>
          <SaveIndicator />
        </Group>
      )}
      <LanguageSwitch />
      {panels}
    </header>
  );
}

function PanelToggle(props: {
  show: string;
  hide: string;
  shown: boolean;
  toggle: (shown: boolean) => void;
  icon: string;
}) {
  return (
    <ActionIcon
      variant={props.shown ? "light" : "default"}
      aria-label={props.show}
      aria-pressed={props.shown}
      title={props.shown ? props.hide : props.show}
      onClick={() => props.toggle(!props.shown)}
    >
      {props.icon}
    </ActionIcon>
  );
}

function UnsavedDialog() {
  const t = useMessages();
  const blocked = useProject((state) => state.blocked);
  const resolve = useProject((state) => state.resolveBlocked);
  return (
    <Modal
      opened={blocked !== null}
      onClose={() => void resolve("stay")}
      title={t.unsaved.title}
    >
      <Text mb="md">{t.unsaved.body}</Text>
      <Group justify="flex-end">
        <Button variant="subtle" color="red" onClick={() => void resolve("discard")}>
          {t.unsaved.discard}
        </Button>
        <Button variant="default" onClick={() => void resolve("stay")}>
          {t.unsaved.stay}
        </Button>
        <Button onClick={() => void resolve("retry")}>{t.unsaved.retry}</Button>
      </Group>
    </Modal>
  );
}
