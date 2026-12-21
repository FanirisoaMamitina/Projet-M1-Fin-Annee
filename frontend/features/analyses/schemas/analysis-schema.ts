import { z } from 'zod'

export const analysisBatchSchema = z.object({
  offer_id: z.number().int().positive(),
  cv_ids: z.array(z.number().int().positive()).min(1, 'Sélectionnez au moins un CV.'),
})
