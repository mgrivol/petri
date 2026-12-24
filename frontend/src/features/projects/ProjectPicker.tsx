import { Alert, Button, Container, Group, Paper, Stack, Text, TextInput, Title } from "@mantine/core";
import { useState } from "react";
import { useDescribe, useMessages } from "../../state/languageStore";
import { useProject } from "../../state/projectStore";
import { LanguageSwitch } from "../language/LanguageSwitch";

export function ProjectPicker() {
  const { projects, error, createProject, openProject, start } = useProject();
  const t = useMessages();
  const describe = useDescribe();
  const [name, setName] = useState("");

  return (
    <Container size="xs" py="xl">
      <Group justify="space-between">
        <Title order={1}>petri</Title>
        <LanguageSwitch />
      </Group>
      <Text c="dimmed" mb="lg">
        {t.projects.intro}
      </Text>
      {error && (
        <Alert color="red" role="alert" mb="md">
          <Group justify="space-between">
            {describe(error)}
            <Button size="compact-sm" variant="white" onClick={() => void start()}>
              {t.common.retry}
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
              label={t.projects.newProject}
              placeholder={t.projects.placeholder}
              maxLength={200}
              value={name}
              onChange={(event) => setName(event.currentTarget.value)}
            />
            <Button type="submit" disabled={!name.trim()}>
              {t.projects.create}
            </Button>
          </Group>
        </form>
      </Paper>
      {projects && projects.length > 0 && (
        <Stack gap="xs">
          <Title order={2} size="h4">
            {t.projects.open}
          </Title>
          {projects.map((project) => (
            <Button
              key={project.id}
              variant="default"
              justify="space-between"
              rightSection={
                <Text size="sm" c="dimmed">
                  {t.projects.plates(project.plate_count)}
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
