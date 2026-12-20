import { ProductArt } from "@/components/product-art";
import type { Product } from "@/lib/api/types";
import { photoSources } from "@/lib/media";

/** The product's photo, or a drawing until it has one. The name is always written beside it. */
export function ProductPicture({ product, sizes }: { product: Product; sizes: string }) {
  if (!product.image_id) {
    return <ProductArt product={product.slug} category={product.category_slug} />;
  }
  return (
    // Already made in the right sizes by the API, so Next has nothing left to optimise.
    // eslint-disable-next-line @next/next/no-img-element
    <img
      {...photoSources(product.image_id)}
      sizes={sizes}
      alt=""
      loading="lazy"
      className="size-full rounded-lg object-cover"
    />
  );
}
