/** Each policy page and how many sections its text has in `messages`. */
export const POLICIES = { terms: 5, privacy: 6, refunds: 6, delivery: 3, contact: 3 } as const;

export type Policy = keyof typeof POLICIES;

export const POLICY_NAMES = Object.keys(POLICIES) as Policy[];

export const isPolicy = (name: string): name is Policy => name in POLICIES;
