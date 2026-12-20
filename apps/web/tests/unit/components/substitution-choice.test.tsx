import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { useState } from "react";
import { expect, test, vi } from "vitest";
import { SubstitutionChoice, type Wishes } from "@/components/checkout/substitution-choice";
import type { CartLine } from "@/lib/api/types";
import messages from "../../../messages/en.json";

const line = (variant_id: string, name_en: string) => ({ variant_id, name_en }) as CartLine;
const LINES = [line("dal", "Toor Dal"), line("tomato", "Tomato")];

function show(onChange: (wishes: Wishes) => void) {
  function Held() {
    const [wishes, setWishes] = useState<Wishes>({});
    const change = (next: Wishes) => {
      setWishes(next);
      onChange(next);
    };
    return <SubstitutionChoice lines={LINES} wishes={wishes} usual="refund" onChange={change} />;
  }
  render(
    <NextIntlClientProvider locale="en" messages={messages}>
      <Held />
    </NextIntlClientProvider>,
  );
}

test("one answer counts for every item", async () => {
  const onChange = vi.fn();
  show(onChange);
  const all = screen.getByLabelText("For every item");
  expect(all).toHaveDisplayValue("Give me a refund");

  await userEvent.selectOptions(all, "Send something similar");

  expect(onChange).toHaveBeenCalledWith({ dal: "replace_similar", tomato: "replace_similar" });
});

test("each item can have its own answer", async () => {
  const onChange = vi.fn();
  show(onChange);

  await userEvent.click(screen.getByRole("button", { name: "Choose for each item" }));
  await userEvent.selectOptions(screen.getByLabelText("Tomato"), "Send something similar");

  expect(onChange).toHaveBeenCalledWith({ tomato: "replace_similar" });
  expect(screen.getByLabelText("Toor Dal")).toHaveDisplayValue("Give me a refund");
});
