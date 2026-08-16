import { apiFetch } from "@/lib/api/backend";
import type { AgentSchedule, UpdateAgentScheduleInput } from "@/lib/types";

interface AgentSchedulesPutBody {
  schedules: UpdateAgentScheduleInput[];
}

export const agentScheduleService = {
  async list(engagementId: string): Promise<AgentSchedule[]> {
    return apiFetch<AgentSchedule[]>(
      `/api/v1/engagements/${engagementId}/agent-schedules`,
    );
  },

  async update(
    engagementId: string,
    schedules: UpdateAgentScheduleInput[],
  ): Promise<AgentSchedule[]> {
    const body: AgentSchedulesPutBody = { schedules };
    return apiFetch<AgentSchedule[]>(
      `/api/v1/engagements/${engagementId}/agent-schedules`,
      {
        method: "PUT",
        body: JSON.stringify(body),
      },
    );
  },
};
