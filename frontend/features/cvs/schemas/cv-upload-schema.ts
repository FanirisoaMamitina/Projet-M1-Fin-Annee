import { z } from 'zod'
import { MAX_CV_FILE_SIZE } from '@/lib/constants'

export const cvFileSchema = z.custom<File>((value) => value instanceof File && /\.(pdf|docx)$/i.test(value.name) && value.size <= MAX_CV_FILE_SIZE, 'Sélectionnez un fichier PDF ou DOCX de 10 Mo maximum.')
