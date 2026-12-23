import { expect, test } from "@playwright/test";
import { latestRevision, newProject, startManualCount, total } from "./helpers";

// Informal measurements (T11). Only a gross slowdown fails the test.
for (const count of [0, 1000, 3500]) {
  test(`pan and zoom with ${count} markers`, async ({ page }) => {
    await newProject(page);
    await startManualCount(page);
    const revision = await latestRevision(page);
    const append = Array.from({ length: count }, (_, i) => {
      const radius = 400 * Math.sqrt((i + 0.5) / count);
      const angle = i * 2.399963;
      return {
        id: `e${i}`,
        action: "add",
        marker_id: `m${i}`,
        after: [600 + radius * Math.cos(angle), 500 + radius * Math.sin(angle)],
      };
    });
    const response = await page.request.post(`/api/revisions/${revision.id}/edits`, {
      data: { request_id: `bulk-${Date.now()}`, expected_sequence: 2, keep: 0, append },
    });
    expect(response.ok()).toBe(true);
    await page.reload();
    await total(page, count);

    const p95 = await page.evaluate(async () => {
      const viewer = document.getElementById("viewer")!;
      const box = viewer.getBoundingClientRect();
      const intervals: number[] = [];
      let last = performance.now();
      for (let frame = 0; frame < 120; frame++) {
        viewer.dispatchEvent(
          new WheelEvent("wheel", {
            deltaY: frame % 40 < 20 ? -40 : 40,
            clientX: box.x + box.width / 2,
            clientY: box.y + box.height / 2,
            cancelable: true,
          }),
        );
        await new Promise(requestAnimationFrame);
        const now = performance.now();
        intervals.push(now - last);
        last = now;
      }
      return intervals.sort((a, b) => a - b)[Math.floor(intervals.length * 0.95)]!;
    });
    console.log(`${count} markers: p95 frame interval ${p95.toFixed(1)} ms`);
    expect(p95).toBeLessThan(100);
  });
}
