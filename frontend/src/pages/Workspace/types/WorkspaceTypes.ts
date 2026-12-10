import type { ScenarioListItem } from '@/api/types/IScenarioTypes';

export interface ScenarioCardsProps {
  items: ScenarioListItem[];
  filtered?: boolean;
  onClearFilter?: () => void;
  onOpen: (item: ScenarioListItem) => void;
  onCreate?: () => void;
  isLoading: boolean;
  error?: Error | null;
  currentId?: string;
  onRetry: () => void;
}
