import type { RoleName } from '../context/AuthContext'

export const ALL_ROLES: RoleName[] = ['Admin', 'Data Operations', 'Analyst', 'Read-only']

export const ROUTE_ROLES: Record<string, RoleName[]> = {
  '/': ['Admin', 'Data Operations', 'Analyst', 'Read-only'],
  '/intake': ['Admin', 'Data Operations', 'Analyst'],
  '/upload': ['Admin', 'Data Operations'],
  '/pipeline-designer': ['Admin', 'Data Operations', 'Analyst', 'Read-only'],
  '/bank-pipelines': ['Admin', 'Data Operations', 'Analyst', 'Read-only'],
  '/widgets': ['Admin', 'Data Operations', 'Analyst', 'Read-only'],
  '/campaigns': ['Admin', 'Data Operations', 'Analyst', 'Read-only'],
  '/runs': ['Admin', 'Data Operations', 'Analyst', 'Read-only'],
  '/approvals': ['Admin', 'Data Operations', 'Analyst'],
  '/suppression': ['Admin', 'Data Operations'],
  '/rules': ['Admin', 'Data Operations', 'Analyst'],
  '/versions': ['Admin', 'Data Operations', 'Analyst', 'Read-only'],
  '/partners': ['Admin', 'Data Operations'],
  '/dbm-reports': ['Admin', 'Data Operations', 'Analyst', 'Read-only'],
  '/admin': ['Admin'],
}

export function canAccessRoute(role: RoleName | undefined, path: string): boolean {
  if (!role) return false
  if (path.startsWith('/runs/')) return ROUTE_ROLES['/runs'].includes(role)
  const allowed = ROUTE_ROLES[path]
  return allowed ? allowed.includes(role) : false
}

export function isWriteRole(role: RoleName | undefined): boolean {
  return role === 'Admin' || role === 'Data Operations'
}

export function canVerifyDbmReport(role: RoleName | undefined): boolean {
  return role === 'Admin' || role === 'Data Operations' || role === 'Analyst'
}
