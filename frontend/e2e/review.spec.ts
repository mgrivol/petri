import { readFile } from "node:fs/promises";
import { expect, test, type Page } from "@playwright/test";
import {
  button,
  clickAt,
  drag,
  fixture,
  LANDMARK,
  latestRevision,
  newProject,
  onImage,
  onPage,
  plates,
  saved,
  startManualCount,
  tool,
  total,
} from "./helpers";
import { readFileSync } from "node:fs";

test("T02: a batch with duplicates and bad files keeps every good one", async ({ page }) => {
  await newProject(page, ["orientation_1.jpg"]);
  const jpeg = readFileSync(fixture("orientation_6.jpg"));
  const file = (name: string, buffer: Buffer) => ({ name, mimeType: "image/jpeg", buffer });
  await page.locator("input[type=file]").setInputFiles([
    file("same.jpg", jpeg),
    file("same.jpg", jpeg),
    file("broken.jpg", jpeg.subarray(0, 1200)),
    file("notes.jpg", Buffer.from("not an image")),
    file("c.jpg", jpeg),
    file("d.jpg", jpeg),
  ]);
  const alert = page.getByRole("alert");
  await expect(alert).toContainText("2 files were not added");
  await expect(alert).toContainText("broken.jpg: The image data is damaged");
  await expect(alert).toContainText("notes.jpg: This is not a readable JPEG or PNG");
  await expect(page.locator("nav .plate-item")).toHaveCount(5);
  await expect(page.locator("nav .plate-item").nth(2)).toContainText("3. same.jpg");

  await page.getByLabel("Identifier").fill("Água, \"A\" 1");
  await page.getByLabel("Notes").fill("First dilution");
  await page.getByLabel("Notes").blur();
  await expect(page.locator("nav .plate-item").first()).toContainText("Água, \"A\" 1");
  await page.reload();
  await expect(page.getByLabel("Identifier")).toHaveValue("Água, \"A\" 1");
  await expect(page.getByLabel("Notes")).toHaveValue("First dilution");
});

test("T03/T04: a landmark stays aligned through zoom, pan and reload", async ({ page }) => {
  await newProject(page);
  await startManualCount(page);
  await tool(page, "Add");

  // Wheel events report whole pixels, so anchor the zoom on one.
  const exact = await onPage(page, LANDMARK);
  const target = { x: Math.round(exact.x), y: Math.round(exact.y) };
  const anchor = await onImage(page, target);
  await page.mouse.move(target.x, target.y);
  for (let i = 0; i < 12; i++) await page.mouse.wheel(0, -120);
  await expect(page.getByLabel("Zoom level")).not.toHaveText("80%");
  const zoomed = await onImage(page, target);
  expect(zoomed.x).toBeCloseTo(anchor.x, 6);
  expect(zoomed.y).toBeCloseTo(anchor.y, 6);
  await page.keyboard.down("Space");
  await page.mouse.down();
  await page.mouse.move(target.x - 90, target.y + 70, { steps: 4 });
  await page.mouse.up();
  await page.keyboard.up("Space");
  await total(page, 0);

  // The pixel under the computed position really is the red landmark.
  const at = await onPage(page, LANDMARK);
  const shot = await page.screenshot({ clip: { x: at.x - 1, y: at.y - 1, width: 2, height: 2 } });
  const red = await page.evaluate(async (data) => {
    const bitmap = await createImageBitmap(await (await fetch(`data:image/png;base64,${data}`)).blob());
    const context = new OffscreenCanvas(2, 2).getContext("2d")!;
    context.drawImage(bitmap, 0, 0);
    return [...context.getImageData(0, 0, 1, 1).data];
  }, shot.toString("base64"));
  expect(red[0]).toBeGreaterThan(200);
  expect(red[1]).toBeLessThan(60);

  await clickAt(page, LANDMARK);
  await total(page, 1);
  await saved(page);
  await page.reload();
  await total(page, 1);
  const [x, y] = (await latestRevision(page)).corrections[0]!.after!;
  expect(Math.abs(x - LANDMARK.x)).toBeLessThan(1);
  expect(Math.abs(y - LANDMARK.y)).toBeLessThan(1);
});

test("T04: outline resize, rotation, reset and an outline outside the image", async ({ page }) => {
  await newProject(page);
  const radius = page.getByLabel("Radius 1");
  await expect(radius).toHaveValue("420");
  // Default circle: center (600, 500), radius 420. Drag the right-hand handle inwards.
  await drag(page, { x: 1020, y: 500 }, { x: 920, y: 500 });
  const narrowed = Number(await radius.inputValue());
  expect(Math.abs(narrowed - 370)).toBeLessThan(2);
  await expect(page.getByLabel("Radius 2")).toHaveValue("420");
  await drag(page, { x: 920, y: 500 }, { x: 1020, y: 500 });
  expect(Math.abs(Number(await radius.inputValue()) - 420)).toBeLessThan(2);

  await page.getByLabel("Radius 1").fill("550");
  await page.getByLabel("Rotation (°)").fill("90");
  await expect(page.getByRole("alert")).toContainText("outside the photograph");
  await expect(button(page, "Confirm outline")).toBeDisabled();
  await button(page, "Reset to circle").click();
  await expect(button(page, "Confirm outline")).toBeEnabled();

  // Dragging inside the outline moves it.
  await drag(page, { x: 600, y: 500 }, { x: 610, y: 505 });
  expect(Math.abs(Number(await page.getByLabel("Center X").inputValue()) - 610)).toBeLessThan(2);
  await page.getByLabel("Radius 1").fill("0");
  await expect(page.getByRole("alert")).toContainText("too small");
});

test("T06: marker edits, undo, redo, branching and hidden overlays", async ({ page }) => {
  await newProject(page);
  await startManualCount(page);
  await tool(page, "Add");
  for (const x of [400, 500, 600]) await clickAt(page, { x, y: 400 });
  await total(page, 3);
  await clickAt(page, { x: 30, y: 30 });
  await expect(page.locator(".viewer-notice")).toContainText("outside the outline");
  await total(page, 3);

  await tool(page, "Move");
  await drag(page, { x: 400, y: 400 }, { x: 400, y: 600 });
  await drag(page, { x: 500, y: 400 }, { x: 20, y: 20 });
  await expect(page.locator(".viewer-notice")).toContainText("went back");
  await total(page, 3);
  await tool(page, "Remove");
  await clickAt(page, { x: 600, y: 400 });
  await total(page, 2);

  await page.keyboard.press("Control+z");
  await total(page, 3);
  await page.keyboard.press("Control+y");
  await total(page, 2);
  await page.keyboard.press("Control+z");
  await tool(page, "Add");
  await clickAt(page, { x: 700, y: 700 });
  await total(page, 4);
  await expect(button(page, "Redo")).toBeDisabled();

  // Hidden markers are protected, and typing never triggers a shortcut.
  await page.keyboard.down("h");
  await clickAt(page, { x: 650, y: 650 });
  await page.keyboard.up("h");
  await button(page, "Hide overlays").click();
  await page.keyboard.press("Control+z");
  await button(page, "Hide overlays").click();
  await page.getByLabel("Notes").fill("h");
  await page.getByLabel("Notes").press("Control+z");
  await total(page, 4);

  // Delete removes the selected marker.
  await tool(page, "Move");
  await clickAt(page, { x: 700, y: 700 });
  await page.keyboard.press("Delete");
  await total(page, 3);
  await saved(page);

  const revision = await latestRevision(page);
  expect(revision.corrections.map((op) => op.action)).toEqual([
    "add", "add", "add", "move", "add", "remove",
  ]);
  expect(revision.counts.current).toBe(3);
});

test("T07: zero, unreviewable and correcting a completed review", async ({ page }) => {
  await newProject(page);
  await startManualCount(page);
  await expect(page.getByLabel("Count breakdown")).toContainText("Not completed");
  await button(page, "Complete review").click();
  await button(page, "Confirm zero").click();
  await expect(page.getByRole("heading", { name: "Final count" })).toBeVisible();
  const zero = await latestRevision(page);
  expect(zero.counts.final_count).toBe(0);

  await button(page, "Correct this review").click();
  await expect(page.getByRole("heading", { name: "Current count" })).toBeVisible();
  await tool(page, "Add");
  await clickAt(page, LANDMARK);
  await button(page, "Complete review").click();
  await expect(page.locator("nav .plate-item")).toContainText("Reviewed");
  await expect(page.getByRole("banner")).toContainText("Tool: pan");
  await expect(page.locator("nav .plate-item")).toContainText("1");
  expect((await latestRevision(page)).parent_revision_id).toBe(zero.id);
  expect(await (await page.request.get(`/api/revisions/${zero.id}`)).json()).toEqual(zero);

  // The earlier review can be opened but not edited.
  await page.locator("aside .plate-item").nth(1).click();
  await expect(page.getByText("Earlier review", { exact: true })).toBeVisible();
  await total(page, 0);
  await expect(button(page, "Correct this review")).toHaveCount(0);
  await button(page, "Back to the latest").click();
  await total(page, 1);

  await button(page, "Correct this review").click();
  await button(page, "Mark unreviewable").click();
  await page.getByRole("dialog").getByLabel("Reason").fill("Merged colonies");
  await page.getByRole("dialog").getByRole("button", { name: "Mark unreviewable" }).click();
  await expect(page.getByText("Reason: Merged colonies")).toBeVisible();
  expect((await latestRevision(page)).counts.final_count).toBeNull();
});

test("a changed outline starts a new, empty review", async ({ page }) => {
  await newProject(page);
  await startManualCount(page);
  await tool(page, "Add");
  await clickAt(page, LANDMARK);
  await button(page, "Change outline").click();
  await button(page, "Adjust the outline").click();
  await page.getByLabel("Radius 1").fill("300");
  await button(page, "Confirm outline").click();
  await expect(button(page, "Count manually")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Earlier reviews" })).toBeVisible();
  await page.locator("aside .plate-item").nth(1).click();
  await total(page, 1);
});

test("T08: failed and refused saves keep the edits", async ({ page }) => {
  await newProject(page, ["plate.png", "orientation_1.jpg"]);
  await startManualCount(page);
  await tool(page, "Add");

  // The disk is full: the service refuses for now, and the same edit can be retried.
  await page.route("**/edits", (route) =>
    route.fulfill({
      status: 503,
      json: { code: "storage_failed", message: "The workspace could not be written: disk full" },
    }),
  );
  await clickAt(page, { x: 400, y: 500 });
  await expect(page.locator("aside").getByRole("alert")).toContainText("disk full");
  await button(page, "Save draft image").click();
  await expect(page.getByText("Nothing was exported")).toBeVisible();
  await total(page, 1);
  await page.unroute("**/edits");
  await button(page, "Retry").click();
  await saved(page);
  await expect(page.locator("aside").getByRole("alert")).toHaveCount(0);
  await button(page, "Undo").click();
  await total(page, 0);
  await saved(page);

  // The service commits, but its answer is lost.
  await page.route("**/edits", async (route) => {
    await route.fetch();
    await route.abort();
  });
  await clickAt(page, { x: 500, y: 500 });
  await expect(page.getByRole("banner").getByRole("status")).toHaveText("Not saved");
  await total(page, 1);
  await page.locator("nav .plate-item").nth(1).click();
  await expect(page.getByRole("dialog")).toContainText("not saved");
  await button(page, "Stay here").click();
  await page.unroute("**/edits");
  await button(page, "Retry").click();
  await saved(page);
  let revision = await latestRevision(page);
  expect(revision.corrections).toHaveLength(1);

  // Another window changes the same review.
  await page.request.post(`/api/revisions/${revision.id}/edits`, {
    data: {
      request_id: `other-${Date.now()}`,
      expected_sequence: revision.save_sequence,
      keep: 0,
      append: [],
    },
  });
  await clickAt(page, { x: 600, y: 500 });
  await expect(page.locator("aside").getByRole("alert")).toContainText("changed elsewhere");
  await total(page, 2);
  revision = await latestRevision(page);
  expect(revision.corrections).toHaveLength(0);
  await button(page, "Reload saved version").click();
  await total(page, 0);
  await saved(page);
});

test("T09: the image and the printed report show the whole reviewed plate", async ({ page }) => {
  await page.addInitScript(() => {
    window.print = () => document.body.setAttribute("data-printed", "yes");
  });
  const exported = async (name: string) => {
    const download = page.waitForEvent("download");
    await button(page, name).click();
    const file = await download;
    return { name: file.suggestedFilename(), content: await readFile(await file.path()) };
  };

  await newProject(page);
  await page.getByLabel("Identifier").fill("Plaque é/1");
  await page.getByLabel("Notes").fill("Pale colonies");
  await startManualCount(page);
  await tool(page, "Add");
  await clickAt(page, LANDMARK);
  await clickAt(page, { x: 500, y: 500 });
  // Exporting saves the latest edit first.
  const draft = await exported("Save draft image");
  expect(draft.name).toMatch(/^Plaque é_1 draft [0-9a-f]{8}\.png$/);

  await button(page, "Complete review").click();
  await expect(page.getByRole("heading", { name: "Final count" })).toBeVisible();
  const whole = await exported("Save annotated image");
  expect(whole.content.equals(draft.content)).toBe(false);

  // The view must not affect the result, and neither must a later change of label.
  const corner = await onPage(page, { x: 200, y: 200 });
  await page.mouse.move(corner.x, corner.y);
  for (let step = 0; step < 5; step++) await page.mouse.wheel(0, -300);
  await button(page, "Hide overlays").click();
  await page.getByLabel("Identifier").fill("Renamed");
  await page.getByLabel("Notes").fill("");
  await page.getByLabel("Identifier").focus();
  await expect(page.locator("nav .plate-item")).toContainText("Renamed");
  const zoomed = await exported("Save annotated image");
  expect(zoomed.name).toBe(whole.name);
  expect(zoomed.content.equals(whole.content)).toBe(true);

  const revision = await latestRevision(page);
  await button(page, "Print report").click();
  const report = page.getByRole("article", { name: "Report" });
  await expect(report.getByRole("heading", { name: "Plaque é/1" })).toBeVisible();
  for (const text of ["Manual count", "Pale colonies", revision.id]) {
    await expect(report).toContainText(text);
  }
  await expect(report.locator("dd").first()).toHaveText("2");
  await button(page, "Print").click();
  await expect(page.locator("body")).toHaveAttribute("data-printed", "yes");
  const shown = await report
    .locator("img")
    .evaluate(async (image: HTMLImageElement) => [
      ...new Uint8Array(await (await fetch(image.src)).arrayBuffer()),
    ]);
  expect(Buffer.from(shown).equals(whole.content)).toBe(true);

  await page.emulateMedia({ media: "print" });
  await expect(report).toBeVisible();
  await expect(page.locator("#root")).toBeHidden();
  await expect(button(page, "Print")).toBeHidden();
  const pdf = await page.pdf({ preferCSSPageSize: true, format: "A4" });
  expect(pdf.toString("latin1").match(/\/Type\s*\/Page\b/g)).toHaveLength(1);
  await page.emulateMedia({ media: "screen" });
  await button(page, "Close").click();
  await expect(report).toHaveCount(0);
});

test("nothing is exported while the review is being completed", async ({ page }) => {
  await newProject(page);
  await startManualCount(page);
  await tool(page, "Add");
  await clickAt(page, LANDMARK);
  await saved(page);
  let answer = () => {};
  const answered = new Promise<void>((resolve) => (answer = resolve));
  await page.route("**/complete", async (route) => {
    const response = await route.fetch();
    await answered;
    await route.fulfill({ response });
  });
  await expect(button(page, "Save draft image")).toBeEnabled();
  await button(page, "Complete review").click();
  await expect(button(page, "Save draft image")).toBeDisabled();
  answer();
  await expect(button(page, "Save annotated image")).toBeEnabled();
  await expect(button(page, "Print report")).toBeEnabled();
});

test("a review cannot be changed while it is being exported", async ({ page }) => {
  await newProject(page);
  await startManualCount(page);
  await tool(page, "Add");
  await clickAt(page, LANDMARK);
  await saved(page);
  let answer = () => {};
  const answered = new Promise<void>((resolve) => (answer = resolve));
  await page.route("**/annotated.png*", async (route) => {
    await answered;
    await route.continue();
  });
  const changes = ["Complete review", "Mark unreviewable", "Change outline"];
  const download = page.waitForEvent("download");
  await button(page, "Save draft image").click();
  for (const name of changes) await expect(button(page, name)).toBeDisabled();
  answer();
  await download;
  for (const name of changes) await expect(button(page, name)).toBeEnabled();
});

test("saving clears only an export problem that saving solves", async ({ page }) => {
  await newProject(page);
  await startManualCount(page);
  await tool(page, "Add");
  const refused = page.getByRole("alert").filter({ hasText: "Nothing was exported" });

  await page.route("**/edits", (route) => route.abort());
  await clickAt(page, LANDMARK);
  await button(page, "Save draft image").click();
  await expect(refused).toContainText("Save the pending edits first.");
  await page.unroute("**/edits");
  await clickAt(page, { x: 500, y: 500 });
  await saved(page);
  await expect(refused).toHaveCount(0);

  const missing = { code: "image_missing", message: "The original photograph is missing." };
  await page.route("**/annotated.png*", (route) => route.fulfill({ status: 409, json: missing }));
  await button(page, "Save draft image").click();
  await expect(refused).toContainText(missing.message);
  const edited = page.waitForResponse("**/edits");
  await clickAt(page, { x: 600, y: 500 });
  await edited;
  await saved(page);
  await expect(refused).toContainText(missing.message);
});

test("a browser that blocks site storage can still be used", async ({ page }) => {
  await page.addInitScript(() => {
    Object.defineProperty(window, "localStorage", {
      get() {
        throw new DOMException("Access is denied for this document.", "SecurityError");
      },
    });
  });
  await newProject(page);
  await startManualCount(page);
  await language(page, "PT");
  await expect(page.locator("html")).toHaveAttribute("lang", "pt-BR");
  await button(page, "Projetos").click();
  await expect(page.getByLabel("Novo projeto")).toBeVisible();
  await expect(page.getByRole("alert")).toHaveCount(0);
});

test("leaving a plate during an export keeps the download and drops the report", async ({
  page,
}) => {
  await page.addInitScript(() => {
    const create = URL.createObjectURL.bind(URL);
    URL.createObjectURL = (content: Blob) => {
      document.documentElement.setAttribute("data-object-url", "created");
      return create(content);
    };
  });
  await newProject(page, ["plate.png", "orientation_6.jpg"]);
  await startManualCount(page);
  await tool(page, "Add");
  await clickAt(page, LANDMARK);
  await button(page, "Complete review").click();

  const leaveDuring = async (name: string) => {
    let answer = () => {};
    const answered = new Promise<void>((resolve) => (answer = resolve));
    await page.route("**/annotated.png*", async (route) => {
      await answered;
      await route.continue();
    });
    const requested = page.waitForRequest("**/annotated.png*");
    await button(page, name).click();
    await requested;
    await page.locator("nav .plate-item").nth(1).click();
    await expect(button(page, "Confirm outline")).toBeVisible();
    const finished = page.waitForEvent("requestfinished", (request) =>
      request.url().includes("annotated.png"),
    );
    answer();
    await finished;
    await page.unroute("**/annotated.png*");
  };

  await leaveDuring("Print report");
  // Give the page time to handle the answer before checking that it ignored it.
  await page.waitForTimeout(200);
  await expect(page.locator("html")).not.toHaveAttribute("data-object-url");
  await expect(page.getByRole("article")).toHaveCount(0);

  await page.locator("nav .plate-item").first().click();
  const download = page.waitForEvent("download");
  await leaveDuring("Save annotated image");
  expect((await download).suggestedFilename()).toMatch(/^plate [0-9a-f]{8}\.png$/);
});

test("switching plates keeps each review separate", async ({ page }) => {
  await newProject(page, ["plate.png", "orientation_6.jpg"]);
  await startManualCount(page);
  await tool(page, "Add");
  await clickAt(page, LANDMARK);
  await page.locator("nav .plate-item").nth(1).click();
  await expect(button(page, "Confirm outline")).toBeVisible();
  await page.locator("nav .plate-item").first().click();
  await total(page, 1);
  const [first, second] = await plates(page);
  expect(first!.latest_revision!.counts.current).toBe(1);
  expect(second!.latest_revision).toBeNull();
});

test("nothing is requested from another host", async ({ page }) => {
  const foreign: string[] = [];
  page.on("request", (request) => {
    if (!/^(http:\/\/127\.0\.0\.1:8123|data:|blob:)/.test(request.url())) foreign.push(request.url());
  });
  await newProject(page);
  await startManualCount(page);
  expect(foreign).toEqual([]);
});

const language = (page: Page, short: "EN" | "PT") =>
  page.getByRole("radiogroup", { name: /^(Language|Idioma)$/ }).getByText(short).click();

test.describe("T14: in a Brazilian Portuguese browser", () => {
  test.use({ locale: "pt-BR" });

  test("the interface starts in Portuguese and remembers another choice", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByLabel("Novo projeto")).toBeVisible();
    await expect(page.locator("html")).toHaveAttribute("lang", "pt-BR");
    await language(page, "EN");
    await expect(page.getByLabel("New project")).toBeVisible();
    await page.reload();
    await expect(page.getByLabel("New project")).toBeVisible();
    await expect(page.locator("html")).toHaveAttribute("lang", "en-US");
  });
});

test("T14: switching language keeps the review and translates what is shown", async ({ page }) => {
  await newProject(page);
  await startManualCount(page);
  await tool(page, "Add");
  await clickAt(page, LANDMARK);
  await clickAt(page, { x: 500, y: 500 });
  await button(page, "Undo").click();
  await total(page, 1);
  await clickAt(page, { x: 30, y: 30 });
  await page.locator("input[type=file]").setInputFiles({
    name: "notes.jpg",
    mimeType: "image/jpeg",
    buffer: Buffer.from("not an image"),
  });
  const alert = page.getByRole("alert");
  await expect(alert).toContainText("This is not a readable JPEG or PNG");
  await page.route("**/api/plates/*", (route) => route.abort());
  await page.getByLabel("Notes").fill("Diluição não salva");

  await language(page, "PT");
  await expect(alert.first()).toContainText("1 arquivo não foi adicionado");
  await expect(alert.first()).toContainText("Este não é um arquivo JPEG ou PNG legível.");
  await expect(page.locator(".viewer-notice")).toHaveText("Esse ponto está fora do contorno.");
  await expect(page.getByRole("banner")).toContainText("Ferramenta: adicionar");
  await expect(page.getByLabel("Observações")).toHaveValue("Diluição não salva");
  // Leaving the notes field tried to save them, and that failure is translated as well.
  await expect(page.locator("main").getByRole("alert")).toContainText("não está respondendo");
  await page.unroute("**/api/plates/*");
  await total(page, 1);
  await button(page, "Refazer").click();
  await total(page, 2);
  await expect(page.getByRole("banner").getByRole("status")).toHaveText("Salvo");
});

test("T14: the report follows the language and the image does not", async ({ page }) => {
  const image = async (name: string) => {
    const download = page.waitForEvent("download");
    await button(page, name).click();
    const file = await download;
    return { name: file.suggestedFilename(), content: await readFile(await file.path()) };
  };
  await newProject(page);
  await startManualCount(page);
  await tool(page, "Add");
  await clickAt(page, LANDMARK);
  await button(page, "Complete review").click();
  const english = await image("Save annotated image");

  await language(page, "PT");
  const portuguese = await image("Salvar imagem anotada");
  expect(portuguese.name).toBe(english.name);
  expect(portuguese.content.equals(english.content)).toBe(true);

  await button(page, "Imprimir relatório").click();
  const report = page.getByRole("article", { name: "Relatório" });
  const { reviewed_at } = await latestRevision(page);
  const date = await page.evaluate((at) => new Date(at!).toLocaleString("pt-BR"), reviewed_at);
  for (const text of ["Contagem final", "Contagem manual", "Revisada", date]) {
    await expect(report).toContainText(text);
  }
});

test("T14: outline fields accept a decimal comma in Portuguese", async ({ page }) => {
  await newProject(page);
  await language(page, "PT");
  // Many number pads type a point, which has to count as the comma.
  await page.getByLabel("Raio 1").clear();
  await page.getByLabel("Raio 1").pressSequentially("250.5");
  await expect(page.getByLabel("Raio 1")).toHaveValue("250,5");
  await page.getByLabel("Raio 1").fill("300,5");
  await expect(page.getByLabel("Raio 1")).toHaveValue("300,5");
  await button(page, "Confirmar contorno").click();
  await expect(button(page, "Contar manualmente")).toBeVisible();
  expect((await latestRevision(page)).roi.rx).toBe(300.5);
});
