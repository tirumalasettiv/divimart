import { expect, test } from "@playwright/test";
import { addAddress, newMobile, PASSWORD, readCode, shoot, signUp } from "./customer";

test.beforeEach(({ page }) => {
  page.on("pageerror", (error) => {
    throw error;
  });
  page.on("console", (message) => {
    // The browser reports every refused request; those refusals are part of what is tested.
    if (message.type() === "error" && !message.text().startsWith("Failed to load resource")) {
      throw new Error(`console: ${message.text()}`);
    }
  });
});

test("a new customer signs up, fills a mixed cart, pays and tracks the order", async ({ page }) => {
  const mobile = newMobile();
  await page.goto("/");
  await expect(page).toHaveURL(/\/login$/);
  await shoot(page, "1-login");

  await page.getByLabel("Mobile number").fill(mobile);
  await page.getByRole("button", { name: "Continue with OTP" }).click();
  await page.getByLabel("6-digit code").fill(await readCode(mobile));
  await page.getByLabel("Create a password").fill(PASSWORD);
  await shoot(page, "2-otp");
  await page.getByRole("button", { name: "Verify and continue" }).click();

  await page.getByRole("button", { name: "Add Sona Masoori Rice, 5 kg bag" }).click();
  await page.getByRole("button", { name: "Add Toor Dal, 1 kg" }).click();
  await page.getByRole("button", { name: "Add Tomato, 1 kg" }).click();
  await page.getByRole("button", { name: "Add one Tomato, 1 kg" }).click();
  const bar = page.getByRole("button", { name: /Review/ });
  await expect(bar).toContainText("4 items");
  await expect(bar).toContainText("₹560");
  await shoot(page, "3-shop");

  await bar.click();
  const sheet = page.getByRole("dialog", { name: "Your cart" });
  await expect(sheet.getByText("Free delivery unlocked")).toBeVisible();
  await shoot(page, "4-cart-sheet");
  await sheet.getByRole("button", { name: "Close" }).click();

  await page.getByRole("link", { name: "Cart" }).click();
  await expect(page.getByRole("region", { name: "Vegetables" })).toContainText("₹60");
  await shoot(page, "5-cart");

  await page.getByRole("link", { name: "Checkout" }).click();
  await addAddress(page);
  await expect(page.getByRole("radio", { name: /Pay all online/ })).toBeChecked();
  await page.getByRole("radio", { name: /Pay rice and pulses on delivery/ }).check();
  await expect(page.getByText("₹500 due on Sunday")).toBeVisible();
  await shoot(page, "6-checkout");

  await page.getByRole("button", { name: /Pay ₹60/ }).click();
  const payment = page.getByRole("dialog", { name: "Test payment" });
  await expect(payment.getByText("No money moves")).toBeVisible();
  await shoot(page, "7-test-payment");
  await payment.getByRole("button", { name: "Pay ₹60 (test)" }).click();

  await expect(page.getByRole("heading", { name: "Thank you. Your order is in." })).toBeVisible();
  await shoot(page, "8-confirmed");
  await page.getByRole("link", { name: "Track order" }).click();
  await expect(page.locator('[aria-current="step"]')).toContainText("Orders close");
  await expect(page.getByText("₹500")).toBeVisible();
  await shoot(page, "9-track");

  await page.getByRole("link", { name: "Orders" }).click();
  await expect(page.getByRole("listitem")).toHaveCount(1);
  await shoot(page, "10-orders");
});

test("a number typed before the page's code has loaded is not lost", async ({ page }) => {
  const held: (() => void)[] = [];
  let isHolding = true;
  await page.route("**/_next/static/**/*.js*", async (route) => {
    if (isHolding) await new Promise<void>((resolve) => held.push(resolve));
    await route.continue();
  });
  const mobile = newMobile();
  await page.goto("/login", { waitUntil: "commit" });
  await page.getByLabel("Mobile number").fill(mobile);
  await expect(page.getByRole("button", { name: "Continue with OTP" })).toBeDisabled();
  await expect(page.getByRole("button", { name: "Log in with password instead" })).toBeDisabled();

  isHolding = false;
  held.forEach((release) => release());
  await page.getByRole("button", { name: "Continue with OTP" }).click();

  await expect(page.getByRole("heading", { name: "Verify your number" })).toBeVisible();
});

test("a rice-only order can be placed with nothing to pay now", async ({ page }) => {
  await signUp(page);
  await page.getByRole("button", { name: "Add Toor Dal, 1 kg" }).click();
  await expect(page.getByRole("button", { name: /Review/ })).toContainText("₹160");
  await page.getByRole("link", { name: "Cart" }).click();
  await expect(page.getByText("₹140 away from free delivery")).toBeVisible();
  await page.getByRole("link", { name: "Checkout" }).click();
  await addAddress(page);

  await page.getByRole("radio", { name: /Pay in cash on delivery/ }).check();
  await page.getByRole("button", { name: /Place order/ }).click();

  await expect(page.getByRole("heading", { name: "Thank you. Your order is in." })).toBeVisible();
  await expect(page.getByText("₹176")).toHaveCount(2);
});

test("a failed payment leaves the order waiting, and it can be paid again", async ({ page }) => {
  await signUp(page);
  await page.getByRole("button", { name: "Add Onion, 1 kg" }).click();
  await expect(page.getByRole("button", { name: /Review/ })).toContainText("₹40");
  await page.getByRole("link", { name: "Cart" }).click();
  await page.getByRole("link", { name: "Checkout" }).click();
  await addAddress(page);
  await page.getByRole("button", { name: /Pay ₹44/ }).click();
  await page.getByRole("button", { name: "Make it fail" }).click();

  await expect(page.getByRole("heading", { name: "Waiting for payment" })).toBeVisible();
  await shoot(page, "11-waiting");
  await page.getByRole("button", { name: "Pay ₹44" }).click();
  await page.getByRole("button", { name: "Pay ₹44 (test)" }).click();

  await expect(page.getByRole("heading", { name: "Thank you. Your order is in." })).toBeVisible();
});

test("the cart and the session survive a reload, logging out and logging in", async ({ page }) => {
  const mobile = await signUp(page);
  await page.getByRole("button", { name: "Add Tomato, 1 kg" }).click();
  await expect(page.getByRole("button", { name: /Review/ })).toContainText("₹30");
  await page.reload();
  await expect(page.getByRole("button", { name: /Review/ })).toContainText("1 item");

  await page.getByRole("link", { name: "Orders" }).click();
  await page.getByRole("button", { name: "Log out" }).click();
  await expect(page).toHaveURL(/\/login$/);
  await page.goto("/cart");
  await expect(page).toHaveURL(/\/login$/);

  await page.getByRole("button", { name: "Log in with password instead" }).click();
  await page.getByLabel("Mobile number").fill(mobile);
  await page.getByLabel("Password").fill("not-my-password");
  await page.getByRole("button", { name: "Log in" }).click();
  await expect(page.getByText("Mobile number or password is wrong.")).toBeVisible();
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Log in" }).click();

  await expect(page.getByRole("button", { name: /Review/ })).toContainText("₹30");
});

test("the whole shop switches to Telugu and stays there", async ({ page }) => {
  await page.goto("/login");
  await page.getByRole("button", { name: "Telugu" }).click();
  await expect(page).toHaveURL(/\/te\/login$/);
  await expect(page.getByLabel("మొబైల్ నంబర్")).toBeVisible();
  await shoot(page, "12-login-te");
  await page.getByRole("button", { name: "English" }).click();
  await signUp(page);
  await page.getByRole("button", { name: "Telugu" }).click();

  await expect(page.getByText("సోనా మసూరి బియ్యం").first()).toBeVisible();
  await page.getByRole("button", { name: "కందిపప్పు, 1 కేజీ చేర్చండి" }).click();
  await expect(page.getByRole("button", { name: /చూడండి/ })).toContainText("₹160");
  await shoot(page, "13-shop-te");
  await page.goto("/");
  await expect(page).toHaveURL(/\/te$/);
});

test("a pincode we do not serve can join the waitlist", async ({ page }) => {
  await signUp(page);
  await page.goto("/checkout/address");
  await page.getByLabel("Pincode").fill("500001");
  await expect(page.getByText("We don't deliver to this pincode yet.")).toBeVisible();
  await page.getByRole("button", { name: "Tell me when you deliver here" }).click();
  await expect(page.getByText("We'll text you when we deliver there.")).toBeVisible();
});

for (const width of [320, 360]) {
  test(`nothing spills over the side at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 740 });
    await signUp(page);
    await page.getByRole("button", { name: "Add Sona Masoori Rice, 25 kg bag" }).click();
    await expect(page.getByRole("button", { name: /Review/ })).toContainText("₹1,525");
    await shoot(page, `14-shop-${width}`);
    for (const path of ["/", "/cart", "/checkout", "/te", "/te/cart", "/te/checkout"]) {
      await page.goto(path);
      await expect(page.getByText("₹1,525").first()).toBeVisible();
      const spill = await page.evaluate(() =>
        [...document.querySelectorAll("header, header *, main, main *")]
          .filter((element) => !element.closest('[role="group"].overflow-x-auto'))
          .filter((element) => !element.classList.contains("sr-only"))
          .filter((element) => element.getBoundingClientRect().right > window.innerWidth + 0.5)
          .map((element) => `${element.tagName} ${element.textContent?.slice(0, 40)}`),
      );
      expect(spill, path).toEqual([]);
    }
  });
}

test("an order can be cancelled before the cutoff, and the money comes back", async ({ page }) => {
  await signUp(page);
  await page.getByRole("button", { name: "Add Tomato, 1 kg" }).click();
  await page.goto("/checkout");
  await addAddress(page);
  await page.getByRole("button", { name: /Pay ₹33/ }).click();
  await page.getByRole("button", { name: "Pay ₹33 (test)" }).click();
  await page.getByRole("link", { name: "Track order" }).click();

  await page.getByRole("button", { name: "Cancel order" }).click();
  await shoot(page, "15-cancel");
  await page.getByRole("button", { name: "Yes, cancel it" }).click();

  await expect(page.getByRole("heading", { name: "Cancelled" })).toBeVisible();
  await expect(page.getByText("₹33")).toBeVisible();
  await expect(page.getByRole("button", { name: "Cancel order" })).toHaveCount(0);
});
