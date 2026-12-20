import { useTranslations } from "next-intl";
import { Link } from "@/i18n/navigation";
import { POLICY_NAMES } from "@/lib/policies";

export function PolicyLinks() {
  const t = useTranslations("policies");
  return (
    <nav aria-label={t("page.all")}>
      <ul className="flex flex-wrap gap-x-4">
        {POLICY_NAMES.map((name) => (
          <li key={name}>
            <Link
              href={`/policies/${name}`}
              className="inline-flex min-h-11 items-center text-sm text-muted underline"
            >
              {t(`${name}.title`)}
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  );
}
