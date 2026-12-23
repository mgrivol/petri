import { Alert, Button, Container, Group, Paper, Stack, Text, TextInput, Title } from "@mantine/core";
import { useState } from "react";
import { useProject } from "../../state/projectStore";

export function ProjectPicker() {
  const { projects, error, createProject, openProject, start } = useProject();
  const [name, setName] = useState("");

  return (
    <Container size="xs" py="xl">
      <Title order={1}>petri</Title>
      <Text c="dimmed" mb="lg">
        Review colony counts in Petri dish photographs. Everything stays on this computer.
      </Text>
      {error && (
        <Alert color="red" role="alert" mb="md">
          <Group justify="space-between">
            {error}
            <Button size="compact-sm" variant="white" onClick={() => void start()}>
              Retry
            </Button>
          </Group>
        </Alert>
      )}
      <Paper withBorder p="md" mb="lg">
        <form
          onSubmit={(event) => {
            event.preventDefault();
            if (name.trim()) void createProject(name);
          }}
        >
          <Group align="end">
            <TextInput
              flex={1}
              label="New project"
              placeholder="For example, Water samples week 12"
              maxLength={200}
              value={name}
              onChange={(event) => setName(event.currentTarget.value)}
            />
            <Button type="submit" disabled={!name.trim()}>
              Create
            </Button>
          </Group>
        </form>
      </Paper>
      {projects && projects.length > 0 && (
        <Stack gap="xs">
          <Title order={2} size="h4">
            Open a project
          </Title>
          {projects.map((project) => (
            <Button
              key={project.id}
              variant="default"
              justify="space-between"
              rightSection={
                <Text size="sm" c="dimmed">
                  {project.plate_count === 1 ? "1 plate" : `${project.plate_count} plates`}
                </Text>
              }
              onClick={() => void openProject(project)}
            >
              {project.name}
            </Button>
          ))}
        </Stack>
      )}
    </Container>
  );
}
