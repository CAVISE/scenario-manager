import { TreeItem } from '@mui/x-tree-view/TreeItem';
import { CaviseIcon } from '@/shared/ui/Iconography';
import { ENTITY_TYPE_KEYS, TYPE_META } from '../constants/sceneTreeConstants';
import type { NavigationNode } from '../types/SceneTreePanelTypes';

type SceneTreeNodeProps = {
  node: NavigationNode;
  onHover: (node: NavigationNode) => void;
  onLeave: () => void;
};

export const SceneTreeNode = ({
  node,
  onHover,
  onLeave,
}: SceneTreeNodeProps) => {
  const typeName = node.kind
    ? ENTITY_TYPE_KEYS[node.kind]
    : node.groupKind
      ? ENTITY_TYPE_KEYS[node.groupKind]
      : null;
  const meta = typeName ? TYPE_META[typeName] : null;
  const isGroup = !node.kind && Boolean(node.groupKind);
  return (
    <TreeItem
      itemId={node.id}
      label={
        <div
          className="stp-node"
          data-scene-id={node.id}
          onMouseEnter={() => onHover(node)}
          onMouseLeave={onLeave}
        >
          <span
            className={`stp-node-icon stp-node-icon--${meta?.tone ?? 'default'}${isGroup ? ' stp-node-icon--group' : ''}`}
            aria-hidden="true"
          >
            <CaviseIcon
              name={meta?.icon ?? 'apartment'}
              size={isGroup ? 'md' : 'sm'}
            />
          </span>
          <span className="stp-node-name">{node.name}</span>
          {meta && (
            <span
              className={`stp-node-badge stp-node-badge--${meta.label.toLowerCase()}`}
            >
              {meta.label}
            </span>
          )}
        </div>
      }
    >
      {node.children?.map((child) => (
        <SceneTreeNode
          key={child.id}
          node={child}
          onHover={onHover}
          onLeave={onLeave}
        />
      ))}
    </TreeItem>
  );
};
