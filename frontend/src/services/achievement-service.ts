/** Achievement service (SS4): catalog with unlock state and progress (`/achievements`). */

import { apiFetch } from "@/lib/api-client";


import { authed } from "./http";

export interface Achievement {
  id_achievement: number;
  name: string;
  description: string;
  badge_path: string;
  unlocked: boolean;
  unlocked_at: string | null;
  progress_current: number;
  progress_target: number;
}

export interface AchievementListData {
  achievements: Achievement[];
  unlocked_count: number;
  total_count: number;
}

export const achievementService = {
  list(): Promise<AchievementListData> {
    return apiFetch<AchievementListData>("/achievements", authed());
  },
};