import { render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { expect, test } from "vitest";
import { Welcome } from "@/components/welcome";
import messages from "../../../messages/en.json";

test("the first screen names the shop and when orders close and arrive", () => {
  render(
    <NextIntlClientProvider locale="en" messages={messages} timeZone="Asia/Kolkata">
      <Welcome />
    </NextIntlClientProvider>,
  );

  expect(screen.getByRole("heading", { level: 1, name: "DiviMart" })).toBeInTheDocument();
  expect(screen.getByText(/order by friday 5 pm/i)).toBeInTheDocument();
  expect(screen.getByText(/delivered on sunday/i)).toBeInTheDocument();
});
