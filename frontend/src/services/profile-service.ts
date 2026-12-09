/**
 * Financial profile of the profile module (SS1): RF_AUT_4, RF_AUT_5, RF_CF_3, RF_CF_5,
 * RNF_PV_2 (AI consent), RNF_PV_3 (CSV export).
 */

import { apiDownload, apiFetch } from "@/lib/api-client";
import type { InitialSetupInput, Profile, ProfileUpdateInput } from "@/types/profile";

export const profileService = {
  get(): Promise<Profile> {
    return apiFetch<Profile>("/profile");
  },

  /** RF_AUT_5: first balance, Safety Buffer and optional estimate. Only once (409 after). */
  setup(input: InitialSetupInput): Promise<Profile> {
    return apiFetch<Profile>("/profile/setup", { method: "POST", body: JSON.stringify(input) });
  },

  /** 409 when the new Safety Buffer brings STS to zero and `confirm_zero_sts` is not true. */
  update(input: ProfileUpdateInput): Promise<Profile> {
    return apiFetch<Profile>("/profile", { method: "PATCH", body: JSON.stringify(input) });
  },

  /** RNF_PV_3: every personal and financial datum in a CSV file. */
  exportCsv(): Promise<{ blob: Blob; filename: string | null }> {
    return apiDownload("/profile/export");
  },

  /** RF_AUT_4: deletes account and data for good; 401 if the password is wrong. */
  deleteAccount(password: string): Promise<null> {
    return apiFetch<null>("/profile", { method: "DELETE", body: JSON.stringify({ password }) });
  },
};
