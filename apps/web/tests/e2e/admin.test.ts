import { expect, test } from "@playwright/test";
import { addAddress, becomeAdmin, shoot, signUp } from "./customer";

test("an admin logs in to the dashboard; a customer never sees it", async ({ page }) => {
  const mobile = await signUp(page);
  await page.goto("/admin");
  await expect(page.getByRole("heading", { name: "This week's list" })).toBeAttached();

  await becomeAdmin(page, mobile);
  await expect(page).toHaveURL(/\/admin$/);
  await expect(page.getByRole("term")).toHaveText([
    "Orders",
    "Orders close",
    "Paid online",
    "Cash due",
  ]);
  await expect(page.getByRole("definition").first()).toHaveText(/^\d+$/);
  await shoot(page, "admin-dashboard-phone");
  await page.setViewportSize({ width: 320, height: 640 });
  await shoot(page, "admin-dashboard-320");
  await page.setViewportSize({ width: 1280, height: 800 });
  await shoot(page, "admin-dashboard-desktop");

  await page.getByRole("button", { name: "Telugu" }).click();
  await expect(page).toHaveURL(/\/te\/admin$/);
  await page.getByRole("button", { name: "English" }).click();
  await page.getByRole("button", { name: "Log out" }).click();
  await expect(page).toHaveURL(/\/login$/);
  await page.goto("/admin");
  await expect(page).toHaveURL(/\/login$/);
});

test("an admin finds an order by its last digits and reveals the number", async ({ page }) => {
  const mobile = await signUp(page);
  await page.getByRole("button", { name: "Add Toor Dal, 1 kg" }).click();
  await page.goto("/checkout");
  await addAddress(page);
  await page.getByRole("radio", { name: /Pay in cash on delivery/ }).check();
  await page.getByRole("button", { name: /Place order/ }).click();
  await expect(page.getByRole("heading", { name: "Thank you. Your order is in." })).toBeVisible();
  await becomeAdmin(page, mobile);

  await page.getByRole("link", { name: "Orders" }).click();
  await page.getByLabel("Last 4 digits of the mobile number").fill(mobile.slice(-4));
  await expect(page).toHaveURL(new RegExp(`mobile_last4=${mobile.slice(-4)}`));
  await page.getByLabel("Payment").selectOption("Cash due");
  await page.getByLabel("Village").selectOption("Repalle");
  const row = page.getByRole("link", { name: /Lakshmi · Repalle/ }).first();
  await expect(row).toContainText(`******${mobile.slice(-4)}`);
  await shoot(page, "admin-orders-phone");

  await row.click();
  await expect(page.getByRole("heading", { name: "Items" })).toBeVisible();
  await expect(page.getByText(mobile.slice(0, 5))).toHaveCount(0);
  await page.getByRole("button", { name: "Show full numbers" }).click();
  const full = `+91 ${mobile.slice(0, 5)} ${mobile.slice(5)}`;
  await expect(page.getByRole("link", { name: full }).first()).toBeVisible();
  await shoot(page, "admin-order-phone");
  await page.setViewportSize({ width: 1280, height: 800 });
  await shoot(page, "admin-order-desktop");

  await page.goBack();
  await expect(page.getByLabel("Payment")).toHaveValue("cod_due");
  await shoot(page, "admin-orders-desktop");

  await page.getByRole("link", { name: "Customers" }).click();
  await expect(page.getByRole("heading", { name: "Customers" })).toBeVisible();
  await page.getByLabel("Last 4 digits of the mobile number").fill(mobile.slice(-4));
  await page.getByRole("link", { name: /Lakshmi/ }).click();
  await page.getByLabel("Reason").fill("Refused the order twice");
  await page.getByRole("button", { name: "Flag as COD defaulter" }).click();
  await expect(page.getByText("must pay everything online")).toBeVisible();
  await shoot(page, "admin-customer-desktop");
  await page.setViewportSize({ width: 360, height: 800 });
  await shoot(page, "admin-customer-phone");
});

test("an admin refunds part of a paid order and changes a setting", async ({ page }) => {
  const mobile = await signUp(page);
  await page.getByRole("button", { name: "Add Tomato, 1 kg" }).click();
  await page.goto("/checkout");
  await addAddress(page);
  await page.getByRole("button", { name: /Pay ₹33/ }).click();
  await page.getByRole("button", { name: "Pay ₹33 (test)" }).click();
  await expect(page.getByRole("heading", { name: "Thank you. Your order is in." })).toBeVisible();
  await becomeAdmin(page, mobile);

  await page.goto(`/admin/orders?mobile_last4=${mobile.slice(-4)}`);
  await page.getByRole("link", { name: /Lakshmi/ }).click();
  await page.getByLabel("Amount to refund (₹)").fill("12.50");
  await page.getByLabel("Reason").fill("Two were bruised");
  await page.getByRole("button", { name: "Refund", exact: true }).click();
  await expect(page.getByText("Up to ₹20.50 can be refunded.")).toBeVisible();
  await page.getByLabel("Amount to refund (₹)").fill("21");
  await page.getByLabel("Reason").fill("Too much");
  await page.getByRole("button", { name: "Refund", exact: true }).click();
  await expect(page.getByText("more than is left to refund")).toBeVisible();
  await expect(async () => {
    await page.reload();
    await expect(page.getByText("Refunded", { exact: true })).toBeVisible({ timeout: 1000 });
  }).toPass();
  await shoot(page, "admin-refund-phone");

  await page.getByRole("link", { name: "Settings" }).click();
  await page.getByLabel("Keep signatures and photos for (months)").fill("13");
  await page.getByRole("button", { name: "Save" }).first().click();
  await expect(page.getByText("Saved.")).toBeVisible();
  await page.reload();
  await expect(page.getByLabel("Keep signatures and photos for (months)")).toHaveValue("13");
  await page.setViewportSize({ width: 1280, height: 1100 });
  await shoot(page, "admin-settings-desktop");
});
