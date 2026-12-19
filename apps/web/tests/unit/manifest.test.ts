import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { expect, test } from "vitest";

const publicDir = join(import.meta.dirname, "../../public");
type Manifest = {
  name: string;
  start_url: string;
  display: string;
  icons: { src: string; sizes: string; purpose?: string }[];
};

function readManifest(): Manifest {
  return JSON.parse(readFileSync(join(publicDir, "manifest.webmanifest"), "utf-8"));
}

test("the manifest has what a phone needs to install the app", () => {
  const manifest = readManifest();

  expect(manifest).toMatchObject({ name: "DiviMart", start_url: "/", display: "standalone" });
  expect(manifest.icons.map((icon) => icon.sizes)).toEqual(
    expect.arrayContaining(["192x192", "512x512"]),
  );
  expect(manifest.icons.some((icon) => icon.purpose === "maskable")).toBe(true);
});

test("every manifest icon exists at its declared size", () => {
  for (const icon of readManifest().icons) {
    const file = join(publicDir, icon.src);
    expect(existsSync(file), icon.src).toBe(true);
    const png = readFileSync(file);
    expect(`${png.readUInt32BE(16)}x${png.readUInt32BE(20)}`).toBe(icon.sizes);
  }
});
