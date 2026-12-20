import { expect, test } from "vitest";
import { POLICIES, POLICY_NAMES } from "@/lib/policies";
import en from "../../../messages/en.json";

test("every policy page shows all of its sections", () => {
  for (const name of POLICY_NAMES) {
    const sections = Object.keys(en.policies[name]).filter((key) => key !== "title");
    expect(sections, name).toEqual(
      Array.from({ length: POLICIES[name] }, (_, index) => `s${index + 1}`),
    );
  }
});
