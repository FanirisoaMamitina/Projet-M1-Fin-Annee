import { testApiConnection } from '@/lib/api/client'
import { apiUrlSchema } from '@/features/settings/schemas/settings-schema'

export const settingsService = {
  testConnection(url: string) {
    const parsed = apiUrlSchema.safeParse(url.trim())
    if (!parsed.success) throw new Error('Saisissez une URL complète, par exemple https://api.example.com/api/v1.')
    return testApiConnection(parsed.data.replace(/\/+$/, ''))
  },
}
