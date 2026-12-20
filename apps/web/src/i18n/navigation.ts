import { createNavigation } from "next-intl/navigation";
import { routing } from "@/i18n/routing";

/** Use these instead of next/link and next/navigation, so links stay in the chosen language. */
export const { Link, useRouter, usePathname } = createNavigation(routing);
