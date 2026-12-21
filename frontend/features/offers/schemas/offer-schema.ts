import { z } from 'zod'

export const offerSchema = z.object({
  title: z.string().trim().min(1, 'Le titre est obligatoire.'),
  description: z.string().trim().min(1, 'La description est obligatoire.'),
  location: z.string().trim().optional(),
  requirements: z.array(z.object({
    skill: z.string().trim().min(1, 'La compétence est obligatoire.'),
    required: z.boolean(),
    expected_level: z.string().trim().nullable(),
  })).min(1, 'Ajoutez au moins une exigence.'),
})

export type OfferFormValues = z.infer<typeof offerSchema>
