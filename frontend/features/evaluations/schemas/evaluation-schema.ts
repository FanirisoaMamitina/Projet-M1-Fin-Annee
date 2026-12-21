import { z } from 'zod'

const extractionMetricsSchema = z.object({
  precision: z.number().nullable(),
  recall: z.number().nullable(),
  f1: z.number().nullable(),
  tp: z.number(),
  fp: z.number(),
  fn: z.number(),
})

const referenceCountsSchema = z.object({ evaluated: z.number(), tp: z.number(), fp: z.number(), fn: z.number(), tn: z.number(), precision: z.number().nullable(), recall: z.number().nullable(), f1: z.number().nullable() })
const referenceErrorSchema = z.object({ candidate: z.string(), filename: z.string(), skill: z.string(), status: z.string(), method: z.string() })

// Le backend peut ne pas encore fournir l'extraction ; ses scores non calculables sont explicitement null.
export const evaluationResponseSchema = z.object({
  annotations: z.number(),
  confusion: z.object({ true_positive: z.number(), false_positive: z.number(), false_negative: z.number(), true_negative: z.number() }).optional(),
  metrics: z.object({ precision: z.number().optional(), recall: z.number().optional(), f1: z.number().optional() }).nullable(),
  by_method: z.record(z.string(), z.object({ precision: z.number().nullable().optional(), recall: z.number().nullable().optional(), f1: z.number().nullable().optional(), annotations: z.number() })).optional(),
  extraction: z.object({
    skills: extractionMetricsSchema,
    education: extractionMetricsSchema,
    experiences: extractionMetricsSchema,
    experiences_with_missing_organization_tolerated: extractionMetricsSchema,
    false_negatives: z.array(z.object({ filename: z.string(), candidate: z.string(), skill: z.string(), evidence: z.string() })),
    records: z.number(),
  }).nullable().optional(),
  reference: referenceCountsSchema.extend({ cvs: z.number(), by_method: z.record(z.string(), referenceCountsSchema), false_positives: z.array(referenceErrorSchema), false_negatives: z.array(referenceErrorSchema) }).nullable().optional(),
  reasons: z.object({ precision: z.string().optional(), recall: z.string().optional(), f1: z.string().optional() }).optional(),
  message: z.string().nullable().optional(),
})