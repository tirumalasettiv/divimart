import { execFileSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import { readFile } from "node:fs/promises";
import path from "node:path";
import { expect, type Page, test } from "@playwright/test";

const REPO_ROOT = path.resolve("../..");
const TEMP = path.join(REPO_ROOT, "temp");

export const PASSWORD = "seven-Sundays";

const digits = (count: number) =>
  Math.floor(Math.random() * 10 ** count)
    .toString()
    .padStart(count, "0");
const taken = new Set<string>();

/**
 * A number nobody else is using, whose last four digits, all the SMS log keeps, are new to it. The
 * last digit is the worker's own, because tests at the same time are not in the log yet.
 */
export function newMobile(): string {
  const log = path.join(TEMP, "sms.log");
  const used = existsSync(log) ? readFileSync(log, "utf8") : "";
  let end: string;
  do {
    end = `${digits(3)}${test.info().parallelIndex % 10}`;
  } while (taken.has(end) || used.includes(`******${end}`));
  taken.add(end);
  return `9${digits(5)}${end}`;
}

export async function shoot(page: Page, name: string) {
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: path.join(TEMP, "screens", `${name}.png`) });
}

/** The code from the newest text message to this number, as the SMS log keeps it. */
export async function readCode(mobile: string): Promise<string> {
  let code = "";
  await expect(async () => {
    const lines = (await readFile(path.join(TEMP, "sms.log"), "utf8")).trim().split("\n");
    const messages = lines.map((line) => JSON.parse(line) as { mobile: string; text: string });
    const newest = messages.findLast((message) => message.mobile.endsWith(mobile.slice(-4)));
    code = /\b\d{6}\b/.exec(newest?.text ?? "")?.[0] ?? "";
    expect(code).not.toBe("");
  }).toPass();
  return code;
}

export async function signUp(page: Page, mobile = newMobile()): Promise<string> {
  await page.goto("/");
  await page.getByLabel("Mobile number").fill(mobile);
  await page.getByRole("button", { name: "Continue with OTP" }).click();
  await page.getByLabel("6-digit code").fill(await readCode(mobile));
  await page.getByLabel("Create a password").fill(PASSWORD);
  await page.getByRole("button", { name: "Verify and continue" }).click();
  await expect(page.getByRole("heading", { name: "This week's list" })).toBeAttached();
  return mobile;
}

export async function addAddress(page: Page) {
  await page.getByRole("link", { name: "Add your delivery address" }).click();
  await page.getByLabel("Pincode").fill("522265");
  await expect(page.getByRole("radio", { name: "Repalle" })).toBeChecked();
  await page.getByLabel("House number and street").fill("1-2, Temple Street");
  await page.getByLabel("Who will receive it?").fill("Lakshmi");
  await page.getByRole("button", { name: "Save address" }).click();
  await expect(page.getByText("1-2, Temple Street, Repalle")).toBeVisible();
}

async function changeRole(page: Page, target: "admin" | "rider", mobile: string, name = "") {
  execFileSync("make", [target, `MOBILE=${mobile}`, `NAME=${name}`], { cwd: REPO_ROOT });
  await page.goto("/orders");
  await page.getByRole("button", { name: "Log out" }).click();
  await logIn(page, mobile);
}

export async function logIn(page: Page, mobile: string) {
  await page.getByRole("button", { name: "Log in with password instead" }).click();
  await page.getByLabel("Mobile number").fill(mobile);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Log in" }).click();
}

/** Turns the signed-in customer into an admin and logs in again, which is when a role takes effect. */
export async function becomeAdmin(page: Page, mobile: string) {
  await changeRole(page, "admin", mobile);
  await expect(page).toHaveURL(/\/admin$/);
}

export async function becomeRider(page: Page, mobile: string, name: string) {
  await changeRole(page, "rider", mobile, name);
  await expect(page).toHaveURL(/\/rider$/);
}
