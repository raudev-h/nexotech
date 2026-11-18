import { request } from '../../lib/api/client'
import type { components } from '../../lib/api/types.gen'

export type JobPostingSummary = components['schemas']['JobPostingSummary']
export type JobPostingStatus = components['schemas']['JobPostingStatus']
export type JobPostingDetail = components['schemas']['JobPostingDetail']
export type JobPostingCreateRequest =
  components['schemas']['JobPostingCreateRequest']
export type JobPostingUpdateRequest =
  components['schemas']['JobPostingUpdateRequest']

export function getPanelJobPostingsRequest(
  token: string,
): Promise<JobPostingSummary[]> {
  return request<JobPostingSummary[]>('/recruiter/job-postings', { token })
}

export function getJobPostingRequest(
  token: string,
  jobPostingId: string,
): Promise<JobPostingDetail> {
  return request<JobPostingDetail>(
    `/recruiter/job-postings/${encodeURIComponent(jobPostingId)}`,
    { token },
  )
}

export function createJobPostingRequest(
  token: string,
  body: JobPostingCreateRequest,
): Promise<JobPostingDetail> {
  return request<JobPostingDetail>('/recruiter/job-postings', {
    method: 'POST',
    token,
    body,
  })
}

export function updateJobPostingRequest(
  token: string,
  jobPostingId: string,
  body: JobPostingUpdateRequest,
): Promise<JobPostingDetail> {
  return request<JobPostingDetail>(
    `/recruiter/job-postings/${encodeURIComponent(jobPostingId)}`,
    {
      method: 'PATCH',
      token,
      body,
    },
  )
}
