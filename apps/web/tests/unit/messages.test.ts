import { expect, test } from "vitest";
import en from "../../messages/en.json";
import te from "../../messages/te.json";

type Tree = { [key: string]: string | Tree };

function flatten(tree: Tree, prefix = ""): [string, string][] {
  return Object.entries(tree).flatMap(([key, value]) =>
    typeof value === "string" ? [[prefix + key, value]] : flatten(value, `${prefix}${key}.`),
  );
}

const placeholders = (text: string) =>
  [...text.matchAll(/\{(\w+)\s*[,}]/g)].map((match) => match[1]).toSorted();

const english = new Map(flatten(en));
const telugu = new Map(flatten(te));

test("every text exists in both languages", () => {
  expect([...telugu.keys()].toSorted()).toEqual([...english.keys()].toSorted());
});

test("both languages fill in the same values", () => {
  for (const [key, text] of english) {
    expect(placeholders(telugu.get(key) ?? ""), key).toEqual(placeholders(text));
  }
});
