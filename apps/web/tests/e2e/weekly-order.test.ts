import { expect, test } from "@playwright/test";
import { addAddress, shoot, signUp } from "./customer";

// The smallest phone, where long Telugu and English labels have the least room.
test.use({ viewport: { width: 320, height: 740 } });

test("a customer sets up a weekly order, changes it, skips a week and stops it", async ({
  page,
}) => {
  await signUp(page);
  await page.getByRole("button", { name: "Add Toor Dal, 1 kg" }).click();
  await expect(page.getByRole("button", { name: /Review/ })).toContainText("₹160");
  await page.goto("/checkout");
  await addAddress(page);
  await page.goto("/cart");
  await page.getByRole("link", { name: "Get this every week" }).click();

  await page.getByRole("button", { name: "Use what is in my cart" }).click();
  await expect(page.getByRole("heading", { name: /^Delivery on Sun/ })).toBeVisible();
  await page.getByLabel("Toor Dal: quantity").selectOption("3");
  await expect(page.getByText("₹480").first()).toBeVisible();
  await page.getByRole("radio", { name: /Pay in cash on delivery/ }).check();
  await expect(page.getByText("Each week we text you a link")).toHaveCount(0);
  await page.reload();
  await expect(page.getByLabel("Toor Dal: quantity")).toHaveValue("3");
  await expect(page.getByRole("radio", { name: /Pay in cash on delivery/ })).toBeChecked();
  const isTooWide = () =>
    page.evaluate(() => document.querySelector("main")!.scrollWidth > window.innerWidth);
  expect(await isTooWide()).toBe(false);
  await shoot(page, "16-weekly-order");
  await page.goto("/te/weekly-order");
  await expect(page.getByRole("heading", { name: "వారపు ఆర్డర్" })).toBeVisible();
  await expect(page.getByText("₹480").first()).toBeVisible();
  expect(await isTooWide()).toBe(false);
  await shoot(page, "17-weekly-order-te");
  await page.getByRole("button", { name: "English" }).click();
  await expect(page).toHaveURL(/\/weekly-order$/);
  await expect(page).not.toHaveURL(/\/te\//);

  // On the last day before the cutoff the week is already settled, so there is nothing to skip.
  const skip = page.getByRole("button", { name: "Skip this week" });
  if (await skip.isVisible()) {
    await skip.click();
    await expect(page.getByText("Not this week.")).toBeVisible();
    await page.getByRole("button", { name: "Order this week after all" }).click();
    await expect(page.getByText(/^Will be ordered on/)).toBeVisible();
  }

  await page.getByRole("button", { name: "Stop the weekly order" }).click();
  await expect(page.getByRole("button", { name: "Use what is in my cart" })).toBeVisible();
});

test("the usual answer for an item that runs out is kept and used at checkout", async ({
  page,
}) => {
  await signUp(page);
  await page.getByRole("link", { name: "Account" }).click();
  const usual = page.getByLabel("If an item runs out");
  await usual.selectOption("Send something similar");
  await page.goto("/");
  await page.getByRole("button", { name: "Add Toor Dal, 1 kg" }).click();
  await expect(page.getByRole("button", { name: /Review/ })).toContainText("₹160");
  await page.goto("/checkout");

  await expect(page.getByLabel("For every item")).toHaveValue("replace_similar");
});
