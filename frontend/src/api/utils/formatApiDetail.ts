import type { ApiErrorDetail } from '../types/IScenarioTypes';

export function formatApiDetail(detail: ApiErrorDetail): string | null {
  if (!detail) return null;
  if (typeof detail === 'string') return detail.trim() ? detail : null;
  if (Array.isArray(detail)) {
    const lines = detail
      .map((issue) => {
        const path = issue.loc
          ?.filter((part: string | number) => part !== 'body')
          .join('.');
        const message = issue.msg ?? 'Validation error';
        return path ? `${path}: ${message}` : message;
      })
      .filter(Boolean);
    return lines.length > 0 ? lines.join('; ') : null;
  }
  // Config generation and runs report why a scenario cannot be built.
  const messages = detail.issues?.map((issue) => issue.message) ?? [];
  return messages.length > 0 ? messages.join('; ') : null;
}
