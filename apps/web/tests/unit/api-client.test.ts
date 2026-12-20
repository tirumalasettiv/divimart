// @vitest-environment node
import { readFile } from "node:fs/promises";
import openapiTS, { astToString } from "openapi-typescript";
import { expect, test } from "vitest";

test("the typed client matches the API contract", async () => {
  const contract = new URL("../../../../packages/api-contract/openapi.json", import.meta.url);
  const committed = await readFile(
    new URL("../../src/lib/api/schema.d.ts", import.meta.url),
    "utf8",
  );

  const fresh = astToString(await openapiTS(contract));

  expect(committed.endsWith(fresh), "run `make api-client`").toBe(true);
});
