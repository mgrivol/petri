import { expect, type Page } from "@playwright/test";
import { fileURLToPath } from "node:url";
import type { Plate, Revision } from "../src/api/client";

export const fixture = (name: string) =>
  fileURLToPath(new URL(`../../tests/fixtures/images/${name}`, import.meta.url));

/** Position of the red square in plate.png. */
export const LANDMARK = { x: 900.5, y: 500.5 };

export async function newProject(page: Page, files: string[] = ["plate.png"]) {
  await page.goto("/");
  await page.getByLabel("New project").fill(`Test ${Date.now()}`);
  await page.getByRole("button", { name: "Create" }).click();
  await page.locator("input[type=file]").setInputFiles(files.map(fixture));
  await expect(page.locator(".viewer[data-image]")).toBeVisible();
}

export async function startManualCount(page: Page) {
  await page.getByRole("button", { name: "Confirm outline" }).click();
  await page.getByRole("button", { name: "Count manually" }).click();
  await expect(page.getByTestId("total")).toHaveText("0");
}

export const tool = (page: Page, name: string) =>
  page.getByRole("radiogroup", { name: "Tool" }).getByText(name, { exact: true }).click();

export const button = (page: Page, name: string) =>
  page.getByRole("button", { name, exact: true });

/** Where a canonical point is on the page right now. */
export async function onPage(page: Page, point: { x: number; y: number }) {
  const viewer = page.locator("#viewer");
  const box = (await viewer.boundingBox())!;
  const view = JSON.parse((await viewer.getAttribute("data-view"))!);
  return { x: box.x + point.x * view.scale + view.x, y: box.y + point.y * view.scale + view.y };
}

/** The canonical point at a position on the page. */
export async function onImage(page: Page, at: { x: number; y: number }) {
  const origin = await onPage(page, { x: 0, y: 0 });
  const { scale } = JSON.parse((await page.locator("#viewer").getAttribute("data-view"))!);
  return { x: (at.x - origin.x) / scale, y: (at.y - origin.y) / scale };
}

export async function clickAt(page: Page, point: { x: number; y: number }) {
  const { x, y } = await onPage(page, point);
  await page.mouse.click(x, y);
}

export async function drag(
  page: Page,
  from: { x: number; y: number },
  to: { x: number; y: number },
) {
  const [start, end] = [await onPage(page, from), await onPage(page, to)];
  await page.mouse.move(start.x, start.y);
  await page.mouse.down();
  await page.mouse.move(end.x, end.y, { steps: 5 });
  await page.mouse.up();
}

export const saved = (page: Page) =>
  expect(page.getByRole("banner").getByRole("status")).toHaveText("Saved");

export const total = (page: Page, value: number) =>
  expect(page.getByTestId("total")).toHaveText(String(value));

/** The plates of the project open in this page, straight from the service. */
export async function plates(page: Page): Promise<Plate[]> {
  const project = await page.evaluate(() => localStorage.getItem("petri.lastProject"));
  return (await page.request.get(`/api/projects/${project}/plates`)).json();
}

export async function latestRevision(page: Page): Promise<Revision> {
  const [plate] = await plates(page);
  return (await page.request.get(`/api/revisions/${plate!.latest_revision!.id}`)).json();
}
