import { expect, type Page, test } from "@playwright/test";
import { addAddress, becomeAdmin, logIn, shoot, signUp } from "./customer";

async function drawPicture(page: Page, label: string) {
  const data = await page.evaluate((text) => {
    const canvas = document.createElement("canvas");
    canvas.width = canvas.height = 800;
    const pen = canvas.getContext("2d")!;
    pen.fillStyle = "#b5651d";
    pen.fillRect(0, 0, 800, 800);
    pen.fillStyle = "#fff";
    pen.font = "60px sans-serif";
    pen.fillText(text, 80, 400);
    return canvas.toDataURL("image/jpeg").split(",")[1]!;
  }, label);
  return { name: "photo.jpg", mimeType: "image/jpeg", buffer: Buffer.from(data, "base64") };
}

test("an admin adds a product with a photo, and a customer finds it by its local name", async ({
  page,
  browser,
}) => {
  const id = Date.now().toString(36);
  await becomeAdmin(page, await signUp(page));
  await page.getByRole("link", { name: "Catalog" }).click();
  await page.getByRole("link", { name: "New product" }).click();
  await page.getByLabel("Category").selectOption("Pulses");
  await page.getByLabel(/Short name for links/).fill(`jaggery-${id}`);
  await page.getByLabel("Name in English").fill(`Jaggery ${id}`);
  await page.getByLabel("Name in Telugu").fill(`బెల్లం ${id}`);
  await page.getByLabel(/Other names/).fill(`bellam ${id}`);
  await page.getByLabel("On sale").check();
  await page.getByLabel("Choose a photo").setInputFiles(await drawPicture(page, id));
  const preview = page.getByRole("img", { name: "Photo" });
  await expect(preview).toBeVisible();
  await page.getByRole("button", { name: "Create the product" }).click();

  const pack = page
    .locator("form")
    .filter({ has: page.getByRole("heading", { name: "New pack" }) });
  await pack.getByLabel("SKU").fill(`jaggery-${id}-500g`);
  await pack.getByLabel("Pack in English").fill("500 g");
  await pack.getByLabel("Pack in Telugu").fill("500 గ్రా");
  await pack.getByLabel("How much is in it").fill("500");
  await pack.getByLabel("Unit").selectOption("g");
  await pack.getByLabel("MRP (₹)").fill("60");
  await pack.getByLabel("Price (₹)").fill("65");
  await pack.getByLabel("Stock on the shelf").fill("20");
  await pack.getByRole("button", { name: "Add the pack" }).click();
  await expect(pack.getByText("The price can't be above the MRP.")).toBeVisible();
  await pack.getByLabel("Price (₹)").fill("55");
  await pack.getByRole("button", { name: "Add the pack" }).click();
  await expect(page.getByRole("heading", { name: `Pack jaggery-${id}-500g` })).toBeVisible();
  await shoot(page, "admin-product-phone");

  const customer = await (await browser.newContext()).newPage();
  await signUp(customer);
  await customer.getByRole("searchbox").fill(`bellam ${id}`);
  await customer.getByRole("link", { name: `Jaggery ${id}` }).click();
  await expect(customer.getByText("₹110 per kg")).toBeVisible();
  await expect(customer.getByText("Cash on delivery available")).toBeVisible();
  await expect
    .poll(() =>
      customer.locator("main img").evaluate((image: HTMLImageElement) => image.naturalWidth),
    )
    .toBeGreaterThan(100);
  await customer.getByRole("button", { name: /Add Jaggery/ }).click();
  await expect(customer.getByRole("button", { name: /Add one Jaggery/ })).toBeVisible();
  await shoot(customer, "product-page");
  await customer.context().close();
});

test("a price list shows its mistakes, then its changes, and saves only when asked", async ({
  page,
}) => {
  const id = Date.now().toString(36);
  await becomeAdmin(page, await signUp(page));
  await page.goto("/admin/catalog/import");
  const header = (await page.locator("code").innerText()).trim();
  const row = (price: string) =>
    `${header}\nghee-${id},pulses,ghee-${id},Ghee ${id},నెయ్యి,500 ml,500 మి.లీ,ml,500,400,${price},5\n`;
  const choose = (text: string) =>
    page
      .getByLabel("CSV file")
      .setInputFiles({ name: "list.csv", mimeType: "text/csv", buffer: Buffer.from(text) });

  await choose(row("450"));
  await expect(page.getByText("price_rupees: above the MRP")).toBeVisible();
  await choose(row("380"));
  await expect(page.getByText("1 pack would change")).toBeVisible();
  await expect(page.getByRole("cell", { name: "₹380" })).toBeVisible();
  await page.getByRole("button", { name: "Save these changes" }).click();
  await expect(page.getByText("1 pack saved.")).toBeVisible();
  await shoot(page, "admin-import-phone");
});

test("an admin orders for a customer who called, and the customer pays the link", async ({
  browser,
}) => {
  const [customer, admin] = await Promise.all(
    [0, 1].map(async () => (await browser.newContext()).newPage()),
  );
  if (!customer || !admin) throw new Error("no browser");
  const [mobile] = await Promise.all([
    signUp(customer),
    (async () => becomeAdmin(admin, await signUp(admin)))(),
  ]);
  await customer.goto("/checkout/address");
  await customer.getByLabel("Pincode").fill("522265");
  await expect(customer.getByRole("radio", { name: "Repalle" })).toBeChecked();
  await customer.getByLabel("House number and street").fill("1-2, Temple Street");
  await customer.getByLabel("Who will receive it?").fill("Lakshmi");
  await customer.getByRole("button", { name: "Save address" }).click();
  await expect(customer).toHaveURL(/\/checkout$/);

  await admin.goto(`/admin/customers?mobile_last4=${mobile.slice(-4)}`);
  await admin.getByRole("link", { name: /Lakshmi/ }).click();
  await admin.getByRole("link", { name: "Order by phone" }).click();
  await admin.getByLabel("Find a product").fill("tomato");
  await admin.getByRole("button", { name: /Add Tomato/ }).click();
  await admin.getByLabel("Find a product").fill("kandi pappu");
  await admin.getByRole("button", { name: /Add Toor Dal, 1 kg/ }).click();
  await admin.getByLabel(/How many Toor Dal/).selectOption("2");
  await admin.getByRole("button", { name: "Show the total" }).click();
  await admin.getByRole("radio", { name: "₹30 online, ₹320 on delivery" }).check();
  await admin.setViewportSize({ width: 1280, height: 900 });
  await shoot(admin, "admin-phone-order");
  await admin.getByRole("button", { name: "Place the order" }).click();
  await expect(admin).toHaveURL(/\/admin\/orders\/[0-9a-f-]{36}$/);
  await expect(admin.getByText(/Waiting for payment · Not paid/)).toBeVisible();

  await customer.goto(admin.url().replace("/admin", ""));
  await customer.getByRole("button", { name: "Pay ₹30" }).click();
  await customer.getByRole("button", { name: "Pay ₹30 (test)" }).click();
  await expect(
    customer.getByRole("heading", { name: "Thank you. Your order is in." }),
  ).toBeVisible();
  await Promise.all([customer.context().close(), admin.context().close()]);
});

test("a customer keeps two addresses, reads the policies and deletes the account", async ({
  page,
}) => {
  const mobile = await signUp(page);
  await page.getByRole("button", { name: "Add Toor Dal, 1 kg" }).click();
  await page.goto("/checkout");
  await addAddress(page);
  await page.getByRole("button", { name: "Change" }).click();
  await page.getByRole("link", { name: "Add another address" }).click();
  await page.getByLabel("Pincode").fill("521121");
  await expect(page.getByRole("radio", { name: "Avanigadda" })).toBeChecked();
  await page.getByLabel("House number and street").fill("7, Canal Road");
  await page.getByLabel("Who will receive it?").fill("Ramesh");
  await page.getByRole("button", { name: "Save address" }).click();
  await expect(page.getByText("7, Canal Road, Avanigadda")).toBeVisible();
  await page.getByRole("button", { name: "Change" }).click();
  await page.getByRole("button", { name: "Deliver here" }).click();
  await expect(page.getByText("1-2, Temple Street, Repalle")).toBeVisible();
  await expect(page.getByText("7, Canal Road")).toHaveCount(0);

  await page.goto("/account");
  await shoot(page, "account");
  await page.getByRole("link", { name: "Privacy" }).click();
  await expect(page.getByRole("heading", { name: "Your rights" })).toBeVisible();
  await page.goto("/account");
  await page.getByRole("button", { name: "Delete my account" }).click();
  await page.getByLabel("Your password").fill("not-the-password");
  await page.getByRole("button", { name: "Delete for good" }).click();
  await expect(page.getByText("That password is not right.")).toBeVisible();
  await page.getByLabel("Your password").fill("seven-Sundays");
  await page.getByRole("button", { name: "Delete for good" }).click();
  await expect(page).toHaveURL(/\/login$/);
  await logIn(page, mobile);
  await expect(page.getByRole("alert").filter({ hasText: /\S/ })).toBeVisible();
  await expect(page).toHaveURL(/\/login$/);
});
