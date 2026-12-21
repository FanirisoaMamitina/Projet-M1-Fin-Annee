import { Avatar, AvatarFallback } from '@/components/ui/avatar'
import { cn } from '@/lib/utils'
import { getInitials, getStableAvatarColor } from '@/types/utils'

export function CandidateAvatar({ name, className }: { name: string; className?: string }) {
  return <Avatar className={className}><AvatarFallback className={cn('font-medium', getStableAvatarColor(name))}>{getInitials(name)}</AvatarFallback></Avatar>
}
