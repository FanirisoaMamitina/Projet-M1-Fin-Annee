import { z } from 'zod'

export const apiUrlSchema = z.string().url('Saisissez une URL valide.')
