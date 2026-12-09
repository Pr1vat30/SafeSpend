/** Goal service (SS5): savings goals and their accrual rule (`/goals`). */

import { apiFetch } from "@/lib/api-client";

const send = (method: string, body: unknown): RequestInit => ({
  method,
  body: JSON.stringify(body),
});

export type GoalStatus = "active" | "completed" | "suspended" | "expired";
export type GoalFrequency = "weekly" | "monthly";

export interface Goal {
  id_goal: number;
  name: string;
  target_amount: string;
  saved_amount: string;
  remaining_amount: string;
  installment_frequency: GoalFrequency;
  installment_amount: string;
  deadline: string;
  status: GoalStatus;
  progress_percentage: number;
  estimated_completion_date: string | null;
  is_overdue: boolean;
  id_recurring_rule: number | null;
}

export interface GoalListData {
  goals: Goal[];
  total_saved: string;
  total_target: string;
}

export interface GoalInput {
  name: string;
  target_amount: string;
  installment_frequency: GoalFrequency;
  installment_amount: string;
  deadline: string;
}

/** Fields to change on a goal: only the keys that are sent are modified. */
export type GoalChanges = Partial<GoalInput> & {
  status?: "active" | "suspended";
};

export const goalService = {
  list(): Promise<GoalListData> {
    return apiFetch<GoalListData>("/goals");
  },

  /** 409 = the accrual makes the risk level worse: repeat with `confirmRisk` after the user agrees. */
  create(input: GoalInput, confirmRisk = false): Promise<Goal> {
    return apiFetch<Goal>(
      "/goals",
      send("POST", { ...input, confirm_risk: confirmRisk }),
    );
  },

  update(id: number, changes: GoalChanges, confirmRisk = false): Promise<Goal> {
    return apiFetch<Goal>(
      `/goals/${id}`,
      send("PATCH", { ...changes, confirm_risk: confirmRisk }),
    );
  },

  extend(id: number, newDeadline: string): Promise<Goal> {
    return apiFetch<Goal>(
      `/goals/${id}/extend`,
      send("POST", { new_deadline: newDeadline }),
    );
  },

  remove(id: number): Promise<null> {
    return apiFetch<null>(`/goals/${id}`, { method: "DELETE" });
  },
};
