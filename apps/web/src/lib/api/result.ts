/** A refusal from the API. `title` is written for the customer, in their language. */
export type Problem = { code: string; title: string; status: number };

export type Result<T> = { ok: true; data: T } | { ok: false; problem: Problem };

/** The request never got an answer. The screen supplies the words for this one. */
export const UNREACHABLE: Problem = { code: "unreachable", title: "", status: 0 };

type Reply<T> = { data?: T; error?: Partial<Problem>; response: Response };

export async function settle<T>(request: Promise<Reply<T>>): Promise<Result<T>> {
  let reply: Reply<T>;
  try {
    reply = await request;
  } catch {
    return { ok: false, problem: UNREACHABLE };
  }
  if (reply.response.ok) return { ok: true, data: reply.data as T };
  const { code, title } = reply.error ?? {};
  // A proxy's own error page is not ours to show.
  if (!code || !title) return { ok: false, problem: UNREACHABLE };
  return { ok: false, problem: { code, title, status: reply.response.status } };
}
