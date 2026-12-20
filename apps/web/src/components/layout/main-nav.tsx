"use client";

import { useTranslations } from "next-intl";
import { useCart } from "@/components/cart/cart-provider";
import { Bag, Clock, House, Person } from "@/components/ui/icons";
import { Link } from "@/i18n/navigation";
import { cn } from "@/lib/cn";

const PLACES = [
  { name: "shop", href: "/", icon: <House /> },
  { name: "cart", href: "/cart", icon: <Bag /> },
  { name: "orders", href: "/orders", icon: <Clock /> },
  { name: "account", href: "/account", icon: <Person /> },
] as const;

export function MainNav({ current }: { current: (typeof PLACES)[number]["name"] }) {
  const t = useTranslations("nav.main");
  const { itemCount } = useCart();

  return (
    <nav
      aria-label={t("label")}
      className="absolute inset-x-4 bottom-3.5 flex h-16 items-center justify-around rounded-full bg-ink px-2 shadow-nav"
    >
      {PLACES.map(({ name, href, icon }) => {
        const isCurrent = name === current;
        return (
          <Link
            key={name}
            href={href}
            aria-current={isCurrent ? "page" : undefined}
            className={cn(
              "flex h-12 min-w-14 flex-col items-center justify-center gap-0.5 text-[11px] font-semibold text-parchment",
              isCurrent &&
                "flex-row gap-2 rounded-full bg-mango px-4 text-[15px] font-bold text-ink",
            )}
          >
            <span className="relative">
              {icon}
              {name === "cart" && itemCount > 0 && (
                <span
                  className={cn(
                    "absolute -top-1.5 -right-2.5 flex h-[18px] min-w-[18px] items-center justify-center rounded-full border-2 border-ink bg-brand px-1 text-[11px] font-bold text-white",
                    isCurrent && "border-mango",
                  )}
                >
                  {itemCount}
                </span>
              )}
            </span>
            {t(name)}
          </Link>
        );
      })}
    </nav>
  );
}
