import { z } from 'zod'

export const reviewActionSchema = z.discriminatedUnion('action', [
  z.object({ action: z.literal('CONFIRM'), note: z.string().optional() }),
  z.object({ action: z.literal('REMOVE'), evidence_text: z.string().optional(), note: z.string().optional() }),
  z.object({ action: z.literal('ADD'), evidence_text: z.string().trim().min(1, 'Saisissez un extrait exact du CV.'), note: z.string().optional() }),
  z.object({ action: z.literal('SET_STATUS'), final_status: z.enum(['found', 'partial', 'not_found']), evidence_text: z.string().optional(), note: z.string().optional() }),
])
