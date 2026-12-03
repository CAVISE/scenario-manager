import * as THREE from 'three';

const MAX_ROAD_SNAP_DISTANCE = 30;

type RoadBoundsTree = {
  closestPointToPoint: (
    point: THREE.Vector3
  ) => { point: THREE.Vector3; distance: number } | null;
};

/**
 * Resolves a placement to the road surface.  Some imported OpenDRIVE meshes
 * cannot be raycast from the current camera angle; in that case use the BVH
 * to snap the cursor's ground-plane projection to the closest lane instead
 * of creating an object off-road.
 */
export function resolveRoadPlacement(
  raycaster: THREE.Raycaster,
  road: THREE.Mesh
): THREE.Vector3 | null {
  const [intersection] = raycaster.intersectObject(road, true);
  if (intersection) return intersection.point.clone();

  const cursorPoint = new THREE.Vector3();
  if (
    !raycaster.ray.intersectPlane(
      new THREE.Plane(new THREE.Vector3(0, 0, 1), 0),
      cursorPoint
    )
  )
    return null;

  const geometry = road.geometry as
    | (THREE.BufferGeometry & {
        boundsTree?: RoadBoundsTree;
      })
    | undefined;
  const boundsTree = geometry?.boundsTree;
  if (!boundsTree) return null;

  road.updateWorldMatrix(true, false);
  const nearest = boundsTree.closestPointToPoint(
    road.worldToLocal(cursorPoint.clone())
  );
  if (!nearest || nearest.distance > MAX_ROAD_SNAP_DISTANCE) return null;

  return road.localToWorld(nearest.point.clone());
}
