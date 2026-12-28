import { ScenarioListItem } from '@/api/types/IScenarioTypes';
import { useScenariosListQuery } from '@editor/hooks/useApiHooks/useScenarioQueries';
import { useEditorStore } from '@/store';
import { useNavigate } from 'react-router-dom';
import { ROUTES } from '../constants/StartPage.constants';
import { useStoreReset } from './useStoreReset';
import { useWorkspacePreferences } from '@/store/ui/useWorkspacePreferences';

export const useScenarioManager = () => {
  const resetStore = useStoreReset();
  const navigate = useNavigate();
  const scenario = useEditorStore((s) => s.Scenario);
  const updateScenario = useEditorStore((s) => s.updateScenario);

  const {
    data: scenarios = [],
    isLoading,
    isError,
    error,
    refetch,
  } = useScenariosListQuery(true);

  const handleCreateNew = () => {
    resetStore();
    navigate(ROUTES.EDITOR);
  };

  const handleOpen = (item: ScenarioListItem) => {
    useWorkspacePreferences.getState().recordOpened(item.scenario_id);
    navigate(
      `${ROUTES.EDITOR}?scenario=${encodeURIComponent(item.scenario_id)}`
    );
  };

  return {
    scenario,
    scenarios,
    isLoading,
    isError,
    error,
    refetch,
    handleCreateNew,
    handleOpen,
    updateScenario,
  };
};
