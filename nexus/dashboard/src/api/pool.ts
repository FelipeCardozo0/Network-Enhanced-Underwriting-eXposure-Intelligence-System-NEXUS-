import apiClient from './client';
import { PoolMetricsResponse } from './types';

export const getPoolMetrics = async (
  fidcId: string,
  forecastMonths: number = 3
): Promise<PoolMetricsResponse> => {
  const { data } = await apiClient.get<PoolMetricsResponse>(
    `/v1/pool/${fidcId}/metrics`,
    { params: { forecast_months: forecastMonths, stress_scenarios: true } }
  );
  return data;
};
