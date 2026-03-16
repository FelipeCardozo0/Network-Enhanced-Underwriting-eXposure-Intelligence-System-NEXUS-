import apiClient from './client';
import { AlertResponse } from './types';

export const getAlerts = async (params?: {
  severity?: string;
  since_hours?: number;
  unacknowledged_only?: boolean;
  limit?: number;
}): Promise<AlertResponse[]> => {
  const { data } = await apiClient.get<AlertResponse[]>('/v1/monitor/alerts', { params });
  return data;
};

export const acknowledgeAlert = async (
  alertId: string,
  analystId: string
): Promise<void> => {
  await apiClient.post(`/v1/monitor/alerts/${alertId}/acknowledge`, {
    analyst_id: analystId,
  });
};
