import { expect, type Page, test } from "@playwright/test";
import { addAddress, becomeAdmin, becomeRider, shoot, signUp } from "./customer";

/** A real picture, drawn in the page, so each one is different. */
async function takePhoto(page: Page, label: string) {
  const data = await page.evaluate((text) => {
    const canvas = document.createElement("canvas");
    canvas.width = 1200;
    canvas.height = 900;
    const pen = canvas.getContext("2d")!;
    pen.fillStyle = "#4a7";
    pen.fillRect(0, 0, 1200, 900);
    pen.fillStyle = "#fff";
    pen.font = "60px sans-serif";
    pen.fillText(text, 80, 400);
    return canvas.toDataURL("image/jpeg").split(",")[1]!;
  }, label);
  await page.locator('input[type="file"]').setInputFiles({
    name: "door.jpg",
    mimeType: "image/jpeg",
    buffer: Buffer.from(data, "base64"),
  });
}

async function sign(page: Page) {
  const pad = page.getByRole("img", { name: "Customer's signature" });
  await pad.scrollIntoViewIfNeeded();
  const box = (await pad.boundingBox())!;
  await page.mouse.move(box.x + 30, box.y + 80);
  await page.mouse.down();
  for (const [x, y] of [
    [90, 30],
    [140, 100],
    [200, 40],
    [280, 90],
  ] as const) {
    await page.mouse.move(box.x + x, box.y + y, { steps: 4 });
  }
  await page.mouse.up();
}

async function buy(page: Page, items: string[], choice: RegExp, pay: RegExp) {
  await page.goto("/");
  for (const item of items) await page.getByRole("button", { name: `Add ${item}` }).click();
  await page.goto("/checkout");
  const add = page.getByRole("link", { name: "Add your delivery address" });
  await expect(page.getByText("DELIVER TO")).toBeVisible();
  if (await add.isVisible()) await addAddress(page);
  await page.getByLabel("For every item").selectOption("Send something similar");
  await page.getByRole("radio", { name: choice }).check();
  await page.getByRole("button", { name: pay }).click();
  const test = page.getByRole("button", { name: /\(test\)/ });
  const thanks = page.getByRole("heading", { name: "Thank you. Your order is in." });
  await expect(test.or(thanks)).toBeVisible();
  if (await test.isVisible()) await test.click();
  await expect(thanks).toBeVisible();
}

async function closeOrders(desk: Page) {
  await desk.goto("/admin");
  await desk.getByRole("button", { name: "Close orders now" }).click();
  await desk.getByLabel("Reason for closing early").fill("Browser test");
  await desk.getByRole("button", { name: "Close orders now" }).click();
  await expect(desk.getByLabel("Reason for closing early")).toHaveCount(0);
}

test("a whole delivery day, with the signal gone at the door", async ({ browser }) => {
  test.setTimeout(60_000);
  const people = await Promise.all(
    ["customer", "admin", "rider"].map(async () => {
      const context = await browser.newContext({
        geolocation: { latitude: 16.0184, longitude: 80.8296, accuracy: 9 },
        permissions: ["geolocation"],
      });
      return { context, page: await context.newPage() };
    }),
  );
  const [customer, admin, rider] = people as [
    (typeof people)[0],
    (typeof people)[0],
    (typeof people)[0],
  ];
  const riderName = `Ravi ${Date.now() % 100_000}`;
  const desk = admin.page;
  await desk.setViewportSize({ width: 1280, height: 900 });
  await Promise.all([
    signUp(customer.page),
    (async () => becomeAdmin(desk, await signUp(desk)))(),
    (async () => becomeRider(rider.page, await signUp(rider.page), riderName))(),
  ]);
  await expect(rider.page.getByText("No round for you right now")).toBeVisible();

  // A week of its own: the one open now may hold orders of other tests.
  await closeOrders(desk);
  await buy(
    customer.page,
    ["Toor Dal, 1 kg", "Tomato, 1 kg"],
    /Pay rice and pulses on delivery/,
    /Pay ₹49/,
  );
  await buy(customer.page, ["Toor Dal, 1 kg"], /Pay in cash on delivery/, /Place order/);
  await closeOrders(desk);

  // The tomatoes are short. The admin sends something similar, then packs and sends out.
  await desk.getByRole("link", { name: "Orders" }).click();
  await desk
    .getByRole("link", { name: /Lakshmi · Repalle/ })
    .nth(1)
    .click();
  await desk.getByRole("button", { name: "Mark short" }).click();
  await desk.getByLabel("Tomato: packed").selectOption("0");
  const instead = desk.getByLabel("Send in place of Tomato");
  const brinjal = instead.getByRole("option", { name: /^Brinjal/ });
  await instead.selectOption((await brinjal.getAttribute("value"))!);
  await shoot(desk, "admin-substitute");
  await desk.getByRole("button", { name: "Save short items" }).click();
  await expect(desk.getByText("0 of 1")).toBeVisible();
  await expect(desk.getByText("sent in place of another item")).toBeVisible();
  await expect(desk.getByText("Item was short")).toBeVisible();

  await desk.getByRole("link", { name: "Delivery" }).click();
  await desk.getByRole("link", { name: "Pick list" }).click();
  await expect(desk.getByRole("heading", { name: /Pick list/ })).toBeVisible();
  await shoot(desk, "delivery-pick-list");
  await desk.getByRole("link", { name: "Back to delivery" }).click();
  await desk.getByRole("button", { name: /Mark all \d+ as packed/ }).click();
  await desk.getByRole("button", { name: "Make rounds" }).click();
  const repalle = desk
    .locator("section")
    .filter({
      has: desk.getByRole("heading", { name: "Route RPL" }),
    })
    .last();
  await repalle.getByLabel("Rider").selectOption(riderName);
  await repalle.getByRole("button", { name: "Send out" }).click();
  await expect(repalle.getByText(/On the road/)).toBeVisible();
  await shoot(desk, "delivery-rounds");
  await repalle.getByRole("link", { name: "Manifest" }).click();
  await expect(desk.getByText("To collect on this round")).toBeVisible();
  await shoot(desk, "delivery-manifest");

  // The rider loads the round, then loses the signal.
  const phone = rider.page;
  await phone.reload();
  const stops = phone.getByRole("listitem").getByRole("button", { name: /Lakshmi/ });
  const count = 2;
  await expect(stops).toHaveCount(count);
  await shoot(phone, "rider-round");
  await rider.context.setOffline(true);
  for (let index = 0; index < count; index += 1) {
    await stops.nth(index).click();
    const due = /₹([\d,.]+)/.exec(
      await phone
        .getByText(/^Collect ₹|^Prepaid/)
        .first()
        .innerText(),
    );
    if (due) await phone.getByLabel("Amount collected (₹)").fill(due[1]!.replaceAll(",", ""));
    await expect(phone.getByRole("button", { name: "Save" })).toBeDisabled();
    await sign(phone);
    await takePhoto(phone, `${riderName} stop ${index}`);
    await expect(phone.getByText("Position found")).toBeVisible();
    if (index === 0) {
      await phone.screenshot({ path: "../../temp/screens/rider-stop.png", fullPage: true });
    }
    await phone.getByRole("button", { name: "Save" }).click();
    await expect(phone.getByRole("heading", { name: "Today's round" })).toBeVisible();
  }
  await expect(phone.getByText("No signal. Your round is saved on this phone.")).toBeVisible();
  await expect(phone.getByText(`${count} stops are waiting to be sent`)).toBeVisible();
  await expect(phone.getByRole("button", { name: "Log out" })).toHaveCount(0);
  await shoot(phone, "rider-offline");

  await rider.context.setOffline(false);
  // `next dev` reloads the page when the network returns, so an empty screen proves nothing.
  await expect(stops.filter({ hasText: "Delivered" })).toHaveCount(count, { timeout: 15_000 });
  await expect(phone.getByText(/waiting to be sent/)).toHaveCount(0);

  // The customer sees it, and the admin sees the proof and counts the cash.
  await customer.page.goto("/orders");
  await customer.page.getByRole("listitem").first().getByRole("link").click();
  await expect(customer.page.getByText("Delivered", { exact: true })).toBeVisible();

  // Something was wrong with the dal.
  const home = customer.page;
  await home.getByRole("button", { name: "Something wrong with this order?" }).click();
  await home.getByLabel("Which item?").selectOption("Toor Dal");
  await home.getByLabel("What is wrong?").selectOption("Spoiled");
  await takePhoto(home, "bad dal");
  await expect(home.getByText("Photo added")).toBeVisible();
  await home.getByRole("button", { name: "Send" }).click();
  await expect(home.getByText("We are looking into it")).toBeVisible();
  await desk.getByRole("link", { name: "Complaints" }).click();
  const complaint = desk.getByRole("article").first();
  await complaint.getByRole("button", { name: "Show the photo" }).click();
  await expect(complaint.getByRole("img")).toBeVisible();
  await complaint.getByLabel("Answer to the customer").fill("Sorry, cash back on Sunday");
  await shoot(desk, "admin-complaint");
  await complaint.getByRole("button", { name: "Send the answer" }).click();
  await expect(desk.getByText("Sorry, cash back on Sunday")).toHaveCount(0);
  await home.reload();
  await expect(home.getByText("₹160 paid back in cash")).toBeVisible();
  await home.goto("/orders");
  await home.getByRole("button", { name: "Order the same as last time" }).click();
  await expect(home.getByRole("region", { name: "Rice and pulses" })).toContainText("Toor Dal");

  await desk.getByRole("link", { name: "Orders" }).click();
  await desk
    .getByRole("link", { name: /Lakshmi · Repalle/ })
    .first()
    .click();
  await desk.getByRole("button", { name: "Show signature and photo" }).click();
  for (const picture of ["Signature", "Where it was delivered"]) {
    await expect
      .poll(() =>
        desk
          .getByRole("img", { name: picture })
          .evaluate((image: HTMLImageElement) => image.naturalWidth),
      )
      .toBeGreaterThan(100);
  }
  await shoot(desk, "delivery-proof");
  await desk.getByRole("link", { name: "Delivery" }).click();
  await takePhoto(desk, "signed sheet");
  await repalle.getByRole("button", { name: "Show the photo of the signed sheet" }).click();
  await expect
    .poll(() =>
      repalle
        .getByRole("img", { name: "Signed sheet 1" })
        .evaluate((image: HTMLImageElement) => image.naturalWidth),
    )
    .toBeGreaterThan(100);
  await shoot(desk, "delivery-signed-sheet");
  const due = await repalle.getByRole("definition").first().innerText();
  await repalle.getByLabel("Cash received (₹)").fill(due.replace(/[₹,]/g, ""));
  await repalle.getByRole("button", { name: "Save the count" }).click();
  await expect(repalle.getByText("Counted")).toBeVisible();
  await desk.getByRole("link", { name: "Reports" }).click();
  await expect(desk.getByRole("heading", { name: "By village" })).toBeVisible();
  const download = desk.waitForEvent("download");
  await desk.getByRole("button", { name: "Download for a spreadsheet" }).click();
  expect((await download).suggestedFilename()).toMatch(/^divimart-\d{4}-\d\d-\d\d\.csv$/);
  await shoot(desk, "admin-report");
  await Promise.all(people.map(({ context }) => context.close()));
});
