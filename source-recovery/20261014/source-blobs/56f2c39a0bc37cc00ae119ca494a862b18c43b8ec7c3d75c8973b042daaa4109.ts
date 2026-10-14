import { z } from "zod";

export const ProjectStatus = z.enum([
  "DRAFT",
  "UPLOADING",
  "INGESTING",
  "ANALYZING",
  "NEEDS_CUSTOMER_INPUT",
  "PLAN_READY",
  "PREVIEWS_READY",
  "AWAITING_APPROVAL",
  "AWAITING_PAYMENT",
  "QUEUED_FOR_RENDER",
  "RENDERING",
  "QUALITY_CHECK",
  "MANUAL_REVIEW",
  "DELIVERED",
  "EXPIRED",
  "PURGED",
]);
export type ProjectStatus = z.infer<typeof ProjectStatus>;

export const JobType = z.enum([
  "INGEST_ASSET",
  "ANALYZE_TRACK",
  "PLAN_MIX",
  "RENDER_PREVIEW",
  "RENDER_FINAL",
  "QUALITY_CHECK",
  "PURGE_PROJECT",
]);
export type JobType = z.infer<typeof JobType>;

export const TransitionTechnique = z.enum([
  "eq_blend",
  "filter_bass_swap",
  "echo_out",
  "quick_cut",
  "loop_assisted",
  "acapella_overlay",
  "scratch_or_backspin",
]);
export type TransitionTechnique = z.infer<typeof TransitionTechnique>;

export const SafeApiError = z.object({
  error: z.object({
    code: z.string().min(1),
    message: z.string().min(1),
    requestId: z.string().min(1),
    recoverable: z.boolean(),
  }),
});
export type SafeApiError = z.infer<typeof SafeApiError>;

export const WorkerEnvelope = z.object({
  payloadVersion: z.literal(1),
  jobId: z.string().uuid(),
  projectId: z.string().uuid(),
  jobType: JobType,
  dedupeKey: z.string().min(1),
  attempt: z.number().int().positive(),
  payload: z.record(z.unknown()),
});
export type WorkerEnvelope = z.infer<typeof WorkerEnvelope>;
