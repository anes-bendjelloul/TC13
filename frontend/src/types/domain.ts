import type {
  ApplicationStatus,
  DecisionType,
  DocumentType,
  EmploymentStatus,
  InterviewStatus,
  JobPostingStatus,
  Recommendation,
  RequestStatus,
  SkillCategory,
  SkillFamily,
} from './enums';
import type { UserBrief } from './auth';

export interface StructureRead {
  id: string;
  name: string;
  description: string | null;
  parent_structure_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface SkillRead {
  id: string;
  recruitment_request_id: string;
  name: string;
  family: SkillFamily;
  category: SkillCategory;
  required_level: string | null;
  needed_day_one: boolean;
  learnable_after_hiring: boolean;
  learning_time: string | null;
  internal_training: boolean;
  justification: string | null;
}

export interface RequestRead {
  id: string;
  structure_id: string;
  manager_id: string;
  title: string;
  reason: string | null;
  number_of_positions: number;
  contract_type: string | null;
  desired_start_date: string | null;
  urgency: string | null;
  status: RequestStatus;
  created_at: string;
  updated_at: string;
}

export interface RequestDetail extends RequestRead {
  responsibilities: string | null;
  hr_comment: string | null;
  decided_by: string | null;
  decision_date: string | null;
  need_summary: string | null;
  missions: string[] | null;
  experience_level: string | null;
  required_education: string | null;
  team_context: string | null;
  constraints: string | null;
  skills: SkillRead[];
}

export interface CriterionRead {
  id: string;
  job_posting_id: string;
  requirement_id: string | null;
  category: string | null;
  value: string;
  synonyms: string[] | null;
  is_mandatory: boolean;
  weight: number | null;
  minimum_level: string | null;
  min_score: number | null;
  created_at: string;
  updated_at: string;
}

export interface AHPRead {
  criteria_ids: string[];
  matrix: number[][];
  weights: Record<string, number>;
  lambda_max: number;
  consistency_index: number;
  consistency_ratio: number;
  is_consistent: boolean;
  validated: boolean;
  weights_validated_by?: string | null;
  weights_validated_at?: string | null;
  locked: boolean;
}

export interface PostingRead {
  id: string;
  recruitment_request_id: string;
  title: string;
  location: string | null;
  contract_type: string | null;
  closing_date: string | null;
  status: JobPostingStatus;
  version: number;
  created_at: string;
  updated_at: string;
}

export interface PostingDetail extends PostingRead {
  created_by: string;
  approved_by: string | null;
  description: string | null;
  responsibilities: string | null;
  required_documents: string[] | null;
  distribution_channels: string[] | null;
  weights_validated_by: string | null;
  weights_validated_at: string | null;
  criteria: CriterionRead[];
  ahp?: AHPRead | null;
  locked: boolean;
}

export interface CandidateRead {
  id: string;
  first_name: string;
  last_name: string;
  email: string;
  phone_number: string | null;
  created_at: string;
  updated_at: string;
}

export interface DocumentRead {
  id: string;
  candidate_id: string;
  application_id: string | null;
  document_type: DocumentType;
  file_name: string;
  mime_type: string | null;
  file_size: number | null;
  created_at: string;
}

export interface ApplicationDetail {
  id: string;
  candidate_id: string;
  job_posting_id: string;
  cv_id: string | null;
  status: ApplicationStatus;
  applied_at: string;
  created_at: string;
  updated_at: string;
  candidate?: CandidateRead | null;
  job_posting_title: string;
  latest_match_score?: number | null;
  latest_match_at?: string | null;
}

export interface InterviewDetail {
  id: string;
  application_id: string;
  scheduled_at: string;
  location: string | null;
  status: InterviewStatus;
  notes: string | null;
  created_at: string;
  updated_at: string;
  evaluators: UserBrief[];
}

export interface EvaluationRead {
  id: string;
  interview_id: string;
  evaluator_id: string;
  overall_score: number | null;
  recommendation: Recommendation | null;
  comments: string | null;
  submitted_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface DecisionDetail {
  id: string;
  application_id: string;
  decided_by: string;
  decision: DecisionType;
  reason: string | null;
  decided_at: string;
  manager_approved_by: string | null;
  manager_approved_at: string | null;
  is_final: boolean;
  is_current: boolean;
  employee_id?: string | null;
}

export interface EmployeeRead {
  id: string;
  candidate_id: string;
  application_id: string | null;
  employee_number: string;
  department: string | null;
  job_title: string | null;
  hire_date: string | null;
  employment_status: EmploymentStatus;
  created_at: string;
  updated_at: string;
}
