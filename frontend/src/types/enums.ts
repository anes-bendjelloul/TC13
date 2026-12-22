/**
 * Backend role & workflow status enums aligned with DOXA API Reference (app/core/enums.py).
 */

export type Role =
  | 'MANAGER'
  | 'HR'
  | 'RECRUITER'
  | 'INTERNAL_EVALUATOR'
  | 'OPERATIONAL_EVALUATOR'
  | 'CANDIDATE'
  | 'EMPLOYEE';

export type RequestStatus =
  | 'DRAFT'
  | 'SUBMITTED'
  | 'NEEDS_CLARIFICATION'
  | 'APPROVED'
  | 'REJECTED'
  | 'CANCELLED';

export type RequestReason = string;
export type ContractType = string;
export type Urgency = string;
export type SkillFamily = string;
export type SkillCategory = 'MUST_HAVE' | 'LEARNABLE' | 'NICE_TO_HAVE' | string;

export type JobPostingStatus =
  | 'DRAFT'
  | 'PENDING_APPROVAL'
  | 'PUBLISHED'
  | 'CLOSED'
  | 'CANCELLED';

export type DocumentType = string;
export type DistributionChannel = string;

export type ApplicationStatus =
  | 'RECEIVED'
  | 'SHORTLISTED'
  | 'REJECTED'
  | 'IN_EVALUATION'
  | 'EVALUATED'
  | 'HIRED'
  | 'NOT_SELECTED'
  | 'WITHDRAWN';

export type InterviewStatus =
  | 'PROPOSED'
  | 'CONFIRMED'
  | 'RESCHEDULE_REQUESTED'
  | 'COMPLETED'
  | 'CANCELLED';

export type Recommendation = string;
export type DecisionType = 'HIRE' | 'REJECT' | 'NO_HIRE';
export type EmploymentStatus = string;
