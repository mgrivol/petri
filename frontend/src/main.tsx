import "@mantine/core/styles.css";
import "./app/app.css";
import { createTheme, MantineProvider } from "@mantine/core";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./app/App";

const theme = createTheme({
  primaryColor: "teal",
  // Dark enough for white button text.
  primaryShade: 9,
  defaultRadius: "sm",
  // System fonts only, so nothing is fetched and nothing needs bundling.
  fontFamily: "system-ui, 'Segoe UI', sans-serif",
});

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <MantineProvider theme={theme} defaultColorScheme="light">
      <App />
    </MantineProvider>
  </StrictMode>,
);
