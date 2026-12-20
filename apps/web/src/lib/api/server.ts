import "server-only";
import createClient from "openapi-fetch";
import { cache } from "react";
import { settle } from "@/lib/api/result";
import type { paths } from "@/lib/api/schema";

/** For public pages only: the server never sees the customer's token. */
const api = createClient<paths>({
  baseUrl: process.env.API_INTERNAL_URL ?? "http://localhost:8000",
  cache: "no-store",
});

export const getCurrentSlot = cache(() => settle(api.GET("/api/v1/slots/current")));

export const getShopStatus = cache(() => settle(api.GET("/api/v1/shop/status")));

export const getCategories = () => settle(api.GET("/api/v1/catalog/categories"));

export const getProduct = (slug: string) =>
  settle(api.GET("/api/v1/catalog/products/{slug}", { params: { path: { slug } } }));

export const getProducts = () =>
  settle(api.GET("/api/v1/catalog/products", { params: { query: { limit: 100 } } }));
