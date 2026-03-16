import apiClient from './client';
import { FullAssessmentResponse, ObligorScoreResponse } from './types';

export interface AssessmentRequest {
  source_id: string;
  source_id_type: 'CNPJ' | 'EIN';
  jurisdiction: 'BR' | 'US';
  requested_amount: number;
  currency: 'BRL' | 'USD';
  tenor_months: number;
  asset_class: string;
  collateral_type?: string;
  language?: 'en' | 'pt';
  generate_memo?: boolean;
}

export const assessObligor = async (
  request: AssessmentRequest
): Promise<FullAssessmentResponse> => {
  const { data } = await apiClient.post<FullAssessmentResponse>(
    '/v1/assess/obligor',
    request
  );
  return data;
};

export const scoreObligor = async (
  source_id: string,
  source_id_type: 'CNPJ' | 'EIN',
  jurisdiction: 'BR' | 'US'
): Promise<ObligorScoreResponse> => {
  const { data } = await apiClient.post<ObligorScoreResponse>(
    '/v1/score/obligor',
    { source_id, source_id_type, jurisdiction, use_cached_features: true }
  );
  return data;
};

export const getMemoStatus = async (assessmentId: string) => {
  const { data } = await apiClient.get(`/v1/memo/${assessmentId}`);
  return data;
};
