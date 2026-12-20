import { useTranslations } from "next-intl";
import { ArrowLeft } from "@/components/ui/icons";
import { Link } from "@/i18n/navigation";

export function PageTitle({
  title,
  subtitle,
  backTo,
}: {
  title: string;
  subtitle?: string;
  backTo: string;
}) {
  const t = useTranslations("common.action");
  return (
    <div className="flex shrink-0 items-center gap-3 border-b border-sand px-4 py-2.5">
      <Link
        href={backTo}
        aria-label={t("back")}
        className="flex size-11 shrink-0 items-center justify-center rounded-full border-[1.5px] border-sand bg-white"
      >
        <ArrowLeft />
      </Link>
      <div className="min-w-0 leading-tight">
        <h1 className="text-xl font-bold tracking-tight">{title}</h1>
        {subtitle && <p className="text-[13px] text-muted">{subtitle}</p>}
      </div>
    </div>
  );
}
