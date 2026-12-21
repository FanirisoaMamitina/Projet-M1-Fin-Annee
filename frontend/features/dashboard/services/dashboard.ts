import { cvsService } from '@/features/cvs/services/cvs'
import { offersService } from '@/features/offers/services/offers'
import { analysesService } from '@/features/analyses/services/analyses'

export const dashboardService = {
  async snapshot() {
    const [cvs, offers, analyses] = await Promise.all([cvsService.list(), offersService.list(), analysesService.list()])
    return { cvs, offers, analyses }
  },
}
