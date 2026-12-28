export type Source = 'camera' | 'gallery' | 'manual' | 'screen';

export interface Step { title: string; explanation: string; formula: string }

export interface Solution {
  recognized_question: string;
  question_latex: string;
  subject: string;
  topic: string;
  topic_title: string;
  short_answer: string;
  answer_latex: string;
  steps: Step[];
  alternatives: string[];
  warnings: string[];
  confidence: number;
  verified: boolean;
  engine: string;
}

export interface SolutionCard {
  id: string;
  question: string;
  subject: string;
  topicTitle: string;
  source: Source;
  saved: boolean;
  createdAt: string;
  solution: Solution;
}

export interface Region { text: string; confidence: number; box: [number, number, number, number] | null }
export interface Page { items: SolutionCard[]; nextCursor: string | null }
export interface User { id: string; name: string; grade: number | null; email: string | null; createdAt: string }
export interface Session { token: string; user: User }
export interface Stats { total: number; saved: number; week: number; subjects: { subject: string; count: number }[] }
export interface QuickAnswer { number: string; option: string; answer: string }
export interface ScreenResult { status: 'ok' | 'private' | 'assessed'; tasks: Region[]; message: string; answers?: QuickAnswer[] }
export interface Hint { topic_title: string; subject: string; idea: string; formula: string; question: string; question_latex: string }
export interface CheckResult { correct: boolean; feedback: string; topic_title: string }
export interface Health { ok: boolean; engine: boolean; ai: boolean; ocr: boolean }
