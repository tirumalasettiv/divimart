import { render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { expect, test, vi } from "vitest";
import { PaymentChoice } from "@/components/checkout/payment-choice";
import messages from "../../../messages/en.json";

const online = { pay_all_online: true, online_payable_paise: 56000, cod_payable_paise: 0 };
const split = { pay_all_online: false, online_payable_paise: 6000, cod_payable_paise: 50000 };

function show(props: Partial<Parameters<typeof PaymentChoice>[0]>) {
  render(
    <NextIntlClientProvider locale="en" messages={messages}>
      <PaymentChoice
        options={[online, split]}
        hasOnlineItems
        hasCodItems
        chosen={online}
        onChoose={vi.fn()}
        {...props}
      />
    </NextIntlClientProvider>,
  );
}

test("a mixed cart offers both ways, with what is due now and at the door", () => {
  show({});

  expect(screen.getByRole("radio", { name: /pay all online/i })).toBeChecked();
  expect(
    screen.getByRole("radio", { name: /rice and pulses on delivery.*₹60.*₹500/i }),
  ).toBeEnabled();
});

test("when the API offers only online payment, nothing hints at another way", () => {
  show({ options: [online] });

  expect(screen.getAllByRole("radio")).toHaveLength(1);
  expect(screen.queryByText(/pay on delivery/i)).not.toBeInTheDocument();
});

test("a vegetables-only cart explains why cash is not offered", () => {
  show({ options: [online], hasCodItems: false });

  expect(screen.getByText(/applies to rice and pulses only/i)).toBeInTheDocument();
});
