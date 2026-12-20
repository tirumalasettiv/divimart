"use client";

import { useLocale, useTranslations } from "next-intl";
import { type FormEvent, useCallback, useState } from "react";
import { Card } from "@/components/admin/card";
import { outlinePill, textLink } from "@/components/ui/button-class";
import { CheckField } from "@/components/ui/check-field";
import { LoadError } from "@/components/ui/load-error";
import { Loading } from "@/components/ui/loading";
import { Notice } from "@/components/ui/notice";
import { SelectField } from "@/components/ui/select-field";
import { TextField } from "@/components/ui/text-field";
import { Link, useRouter } from "@/i18n/navigation";
import { api } from "@/lib/api/browser";
import { type Result, settle } from "@/lib/api/result";
import type { AdminCategory, AdminProduct, AdminVariant } from "@/lib/api/types";
import { parseRupees, rupeesField } from "@/lib/format";
import { nameOf } from "@/lib/local-text";
import { photoSources, uploadPicture } from "@/lib/media";
import { useAction } from "@/lib/use-action";
import { useLoaded } from "@/lib/use-loaded";

const UNITS = ["g", "kg", "ml", "l", "piece", "dozen"] as const;
const AMOUNT = "\\d{1,7}(\\.\\d{1,2})?";

const getCategories = () => settle(api.GET("/api/v1/admin/categories"));

export function NewProductScreen() {
  const { result, reload } = useLoaded(getCategories);
  return (
    <Frame result={result} onRetry={reload}>
      {(categories) => <ProductForm categories={categories} />}
    </Frame>
  );
}

export function ProductScreen({ productId }: { productId: string }) {
  const load = useCallback(async (): Promise<
    Result<{ categories: AdminCategory[]; product: AdminProduct }>
  > => {
    const [categories, product] = await Promise.all([
      getCategories(),
      settle(
        api.GET("/api/v1/admin/products/{product_id}", {
          params: { path: { product_id: productId } },
        }),
      ),
    ]);
    if (!categories.ok) return categories;
    if (!product.ok) return product;
    return { ok: true, data: { categories: categories.data, product: product.data } };
  }, [productId]);
  const { result, reload } = useLoaded(load);
  return (
    <Frame result={result} onRetry={reload}>
      {({ categories, product }) => (
        <>
          <ProductForm categories={categories} product={product} />
          <Packs product={product} onChanged={reload} />
        </>
      )}
    </Frame>
  );
}

function Frame<T>({
  result,
  onRetry,
  children,
}: {
  result: Result<T> | null;
  onRetry: () => void;
  children: (data: T) => React.ReactNode;
}) {
  const t = useTranslations("admin.product");
  return (
    <>
      <Link href="/admin/catalog" className={textLink()}>
        {t("back")}
      </Link>
      {result === null && <Loading />}
      {result && !result.ok && <LoadError message={result.problem.title} onRetry={onRetry} />}
      {result?.ok && <div className="flex flex-col gap-5">{children(result.data)}</div>}
    </>
  );
}

const COD = { follow: null, yes: true, no: false } as const;
const codName = (value: boolean | null) => (value === null ? "follow" : value ? "yes" : "no");

function ProductForm({
  categories,
  product,
}: {
  categories: AdminCategory[];
  product?: AdminProduct;
}) {
  const t = useTranslations("admin.product");
  const tSettings = useTranslations("admin.settings");
  const locale = useLocale();
  const router = useRouter();
  const { run, problem, isBusy } = useAction();
  const [isSaved, setIsSaved] = useState(false);
  const [imageId, setImageId] = useState(product?.image_id ?? null);
  const [fields, setFields] = useState({
    category_id: product?.category_id ?? categories[0]?.id ?? "",
    slug: product?.slug ?? "",
    name_en: product?.name_en ?? "",
    name_te: product?.name_te ?? "",
    aliases: product?.aliases.join(", ") ?? "",
    cod: codName(product?.cod_eligible_override ?? null) as keyof typeof COD,
    active: product?.active ?? false,
  });
  const set = (change: Partial<typeof fields>) => {
    setFields({ ...fields, ...change });
    setIsSaved(false);
  };

  async function save(event: FormEvent) {
    event.preventDefault();
    const { cod, aliases, slug, ...rest } = fields;
    const body = {
      ...rest,
      cod_eligible_override: COD[cod],
      image_id: imageId,
      aliases: aliases
        .split(",")
        .map((alias) => alias.trim())
        .filter(Boolean),
    };
    if (product) {
      await run(
        () =>
          settle(
            api.PATCH("/api/v1/admin/products/{product_id}", {
              params: { path: { product_id: product.id } },
              body,
            }),
          ),
        () => setIsSaved(true),
      );
      return;
    }
    await run(
      () => settle(api.POST("/api/v1/admin/products", { body: { ...body, slug } })),
      (created) => router.replace(`/admin/catalog/${created.id}`),
    );
  }

  return (
    <form onSubmit={save}>
      <Card title={product ? nameOf(product, locale) : t("details")}>
        <div className="grid gap-4 sm:grid-cols-2">
          <SelectField
            label={t("category")}
            value={fields.category_id}
            onChange={(event) => set({ category_id: event.target.value })}
          >
            {categories.map((category) => (
              <option key={category.id} value={category.id}>
                {nameOf(category, locale)}
              </option>
            ))}
          </SelectField>
          <TextField
            label={t("slug")}
            required
            disabled={Boolean(product)}
            pattern="[a-z0-9]+(-[a-z0-9]+)*"
            maxLength={80}
            value={fields.slug}
            onChange={(event) => set({ slug: event.target.value })}
          />
          <TextField
            label={t("nameEn")}
            required
            maxLength={120}
            value={fields.name_en}
            onChange={(event) => set({ name_en: event.target.value })}
          />
          <TextField
            label={t("nameTe")}
            required
            lang="te"
            maxLength={120}
            value={fields.name_te}
            onChange={(event) => set({ name_te: event.target.value })}
          />
          <TextField
            label={t("aliases")}
            value={fields.aliases}
            onChange={(event) => set({ aliases: event.target.value })}
          />
          <SelectField
            label={t("cod")}
            value={fields.cod}
            onChange={(event) => set({ cod: event.target.value as keyof typeof COD })}
          >
            <option value="follow">{t("codFollow")}</option>
            <option value="yes">{t("codYes")}</option>
            <option value="no">{t("codNo")}</option>
          </SelectField>
          <div className="flex items-center gap-4">
            {imageId && (
              // eslint-disable-next-line @next/next/no-img-element
              <img
                {...photoSources(imageId)}
                sizes="96px"
                alt={t("photo")}
                className="size-24 rounded-xl object-cover"
              />
            )}
            <label className={textLink("cursor-pointer")}>
              {t("changePhoto")}
              <input
                type="file"
                accept="image/jpeg,image/png,image/webp"
                onChange={(event) => {
                  const file = event.target.files?.[0];
                  if (!file) return;
                  setIsSaved(false);
                  void run(() => uploadPicture("product", file), setImageId);
                }}
                className="sr-only"
              />
            </label>
          </div>
          <CheckField
            label={t("active")}
            checked={fields.active}
            onChange={(event) => set({ active: event.target.checked })}
          />
        </div>
        <Notice problem={problem} />
        <p role="status" className="text-sm font-semibold text-leaf empty:hidden">
          {isSaved && tSettings("saved")}
        </p>
        <button type="submit" disabled={isBusy} className={outlinePill("mt-3")}>
          {t(product ? "save" : "create")}
        </button>
      </Card>
    </form>
  );
}

function Packs({ product, onChanged }: { product: AdminProduct; onChanged: () => void }) {
  const t = useTranslations("admin.product");
  return (
    <section className="grid items-start gap-4 lg:grid-cols-2">
      <h2 className="text-lg font-bold lg:col-span-2">{t("packs")}</h2>
      {product.variants.map((variant) => (
        <PackForm key={variant.id} variant={variant} onSaved={onChanged} />
      ))}
      <NewPackForm
        // A new empty form once the pack has been added.
        key={product.variants.length}
        productId={product.id}
        onSaved={onChanged}
      />
    </section>
  );
}

type Money = { mrp: string; price: string; stock: string };

function MoneyFields({
  fields,
  onChange,
  reserved,
}: {
  fields: Money;
  onChange: (change: Partial<Money>) => void;
  reserved?: number;
}) {
  const t = useTranslations("admin.product");
  return (
    <div className="grid grid-cols-2 gap-4">
      <TextField
        label={t("mrp")}
        inputMode="decimal"
        required
        pattern={AMOUNT}
        value={fields.mrp}
        onChange={(event) => onChange({ mrp: event.target.value })}
      />
      <TextField
        label={t("price")}
        inputMode="decimal"
        required
        pattern={AMOUNT}
        value={fields.price}
        onChange={(event) => onChange({ price: event.target.value })}
      />
      <TextField
        label={t("stock")}
        hint={reserved ? t("reserved", { count: reserved }) : undefined}
        inputMode="numeric"
        required
        pattern="\d{1,6}"
        value={fields.stock}
        onChange={(event) => onChange({ stock: event.target.value })}
      />
    </div>
  );
}

const amounts = (fields: Money) => ({
  mrp_paise: parseRupees(fields.mrp) ?? 0,
  price_paise: parseRupees(fields.price) ?? 0,
  stock_qty: Number(fields.stock),
});

function PackForm({ variant, onSaved }: { variant: AdminVariant; onSaved: () => void }) {
  const t = useTranslations("admin.product");
  const tSettings = useTranslations("admin.settings");
  const { run, problem, isBusy } = useAction();
  const [isSaved, setIsSaved] = useState(false);
  const [fields, setFields] = useState({
    pack_label_en: variant.pack_label_en,
    pack_label_te: variant.pack_label_te,
    active: variant.active,
    mrp: rupeesField(variant.mrp_paise),
    price: rupeesField(variant.price_paise),
    stock: String(variant.stock_qty),
  });
  const set = (change: Partial<typeof fields>) => {
    setFields({ ...fields, ...change });
    setIsSaved(false);
  };

  async function save(event: FormEvent) {
    event.preventDefault();
    const { mrp, price, stock, ...rest } = fields;
    const { stock_qty, ...prices } = amounts({ mrp, price, stock });
    await run(
      () =>
        settle(
          api.PATCH("/api/v1/admin/variants/{variant_id}", {
            params: { path: { variant_id: variant.id } },
            // Stock moves while this form is open, so it is sent only if it was typed over.
            body: {
              ...rest,
              ...prices,
              ...(stock_qty === variant.stock_qty ? {} : { stock_qty }),
            },
          }),
        ),
      () => {
        setIsSaved(true);
        onSaved();
      },
    );
  }

  return (
    <form onSubmit={save}>
      <Card title={t("pack", { sku: variant.sku })}>
        <div className="flex flex-col gap-4">
          <TextField
            label={t("packEn")}
            required
            value={fields.pack_label_en}
            onChange={(event) => set({ pack_label_en: event.target.value })}
          />
          <TextField
            label={t("packTe")}
            lang="te"
            required
            value={fields.pack_label_te}
            onChange={(event) => set({ pack_label_te: event.target.value })}
          />
          <MoneyFields fields={fields} onChange={set} reserved={variant.reserved_qty} />
          <CheckField
            label={t("active")}
            checked={fields.active}
            onChange={(event) => set({ active: event.target.checked })}
          />
          <Notice problem={problem} />
          <p role="status" className="text-sm font-semibold text-leaf empty:hidden">
            {isSaved && tSettings("saved")}
          </p>
          <button type="submit" disabled={isBusy} className={outlinePill()}>
            {t("save")}
          </button>
        </div>
      </Card>
    </form>
  );
}

function NewPackForm({ productId, onSaved }: { productId: string; onSaved: () => void }) {
  const t = useTranslations("admin.product");
  const { run, problem, isBusy } = useAction();
  const [fields, setFields] = useState({
    sku: "",
    pack_label_en: "",
    pack_label_te: "",
    unit: "kg" as (typeof UNITS)[number],
    pack_qty: "",
    mrp: "",
    price: "",
    stock: "",
  });
  const set = (change: Partial<typeof fields>) => setFields({ ...fields, ...change });

  async function save(event: FormEvent) {
    event.preventDefault();
    const { mrp, price, stock, ...rest } = fields;
    await run(
      () =>
        settle(
          api.POST("/api/v1/admin/products/{product_id}/variants", {
            params: { path: { product_id: productId } },
            body: { ...rest, ...amounts({ mrp, price, stock }), active: true },
          }),
        ),
      onSaved,
    );
  }

  return (
    <form onSubmit={save}>
      <Card title={t("newPack")}>
        <div className="flex flex-col gap-4">
          <TextField
            label={t("sku")}
            required
            pattern="[a-z0-9]+(-[a-z0-9]+)*"
            value={fields.sku}
            onChange={(event) => set({ sku: event.target.value })}
          />
          <TextField
            label={t("packEn")}
            required
            value={fields.pack_label_en}
            onChange={(event) => set({ pack_label_en: event.target.value })}
          />
          <TextField
            label={t("packTe")}
            lang="te"
            required
            value={fields.pack_label_te}
            onChange={(event) => set({ pack_label_te: event.target.value })}
          />
          <div className="grid grid-cols-2 gap-4">
            <TextField
              label={t("packQty")}
              inputMode="decimal"
              required
              pattern="\d{1,7}(\.\d{1,3})?"
              value={fields.pack_qty}
              onChange={(event) => set({ pack_qty: event.target.value })}
            />
            <SelectField
              label={t("unit")}
              value={fields.unit}
              onChange={(event) =>
                set({ unit: UNITS.find((unit) => unit === event.target.value) ?? "kg" })
              }
            >
              {UNITS.map((unit) => (
                <option key={unit}>{unit}</option>
              ))}
            </SelectField>
          </div>
          <MoneyFields fields={fields} onChange={set} />
          <Notice problem={problem} />
          <button type="submit" disabled={isBusy} className={outlinePill()}>
            {t("addPack")}
          </button>
        </div>
      </Card>
    </form>
  );
}
