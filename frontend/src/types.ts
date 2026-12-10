export type User = { id: number; email: string; is_active: boolean; created_at: string }
export type Resume = {
  id: number; filename: string; content_type: string; uploaded_at: string
  analysis: { skills: string[]; education: string[]; experience: string[]; projects: string[]; certifications: string[]; word_count: number }
  rag_chunk_count: number; rag_ingested_at: string | null
}
export type Job = {
  id: number; title: string; company: string | null; location: string | null; description: string
  source_url: string | null; created_at: string
  analysis: { required_skills: string[]; preferred_skills: string[]; detected_skills: string[]; classification_note?: string }
}
export type Application = {
  id: number; job_id: number; status: 'Saved' | 'Applied' | 'Assessment' | 'Interview' | 'Selected' | 'Rejected'
  applied_date: string | null; notes: string; created_at: string
}
export type Match = { id: number; resume_id: number; job_id: number; match_score: number; matching_skills: string[]; missing_skills: string[]; methodology: string; limitations: string[] }
export type InterviewQuestion = { category: string; question: string; difficulty: string; answer_guidance: string; sample_answer: string; explanation: string; resume_evidence: string[] }
export type InterviewPreparation = { preparation_id: number; resume_id: number; job_id: number; provider: string; questions: InterviewQuestion[] }
