from math import dist
from types import SimpleNamespace
from unittest.mock import MagicMock, call

import pytest

try:
    from opencda.core.plan.behavior_agent import BehaviorAgent
    from opencda.core.plan.local_planner_behavior import RoadOption
except ModuleNotFoundError as exc:
    pytest.skip(
        f"simulation dependency is not installed: {exc.name}",
        allow_module_level=True,
    )


def make_agent(*, lane_change_allowed):
    agent = BehaviorAgent.__new__(BehaviorAgent)
    agent.destination_push_flag = 0
    agent.overtake_counter = 0
    agent.lane_change_management = MagicMock(return_value=lane_change_allowed)
    agent.get_local_planner = MagicMock(
        return_value=MagicMock(
            lane_id_change=True,
            lane_lateral_change=True,
        )
    )
    return agent


def test_curve_does_not_mark_lane_change_as_blocked():
    agent = make_agent(lane_change_allowed=False)

    allowed = agent.check_lane_change_permission(
        lane_change_allowed=True,
        collision_detector_enabled=True,
        rk=[0.05, 0.06, 0.05],
    )

    assert allowed is False
    assert agent.lane_change_blocked is False
    agent.lane_change_management.assert_not_called()


def test_adjacent_vehicle_marks_lane_change_as_blocked():
    agent = make_agent(lane_change_allowed=False)

    allowed = agent.check_lane_change_permission(
        lane_change_allowed=True,
        collision_detector_enabled=True,
        rk=[0.0, 0.01, 0.0],
    )

    assert allowed is False
    assert agent.lane_change_blocked is True
    agent.lane_change_management.assert_called_once_with()


class Location(SimpleNamespace):
    def distance(self, other):
        return dist((self.x, self.y, self.z), (other.x, other.y, other.z))


def route_waypoint(index, x, y):
    return SimpleNamespace(
        id=index,
        road_id=index,
        lane_id=-1,
        lane_type="Driving",
        transform=SimpleNamespace(
            location=Location(x=x, y=y, z=0), rotation=SimpleNamespace(yaw=0)
        ),
        get_left_lane=lambda: None,
        get_right_lane=lambda: None,
    )


def test_routes_each_leg_and_keeps_intermediate_points_pending():
    agent = BehaviorAgent.__new__(BehaviorAgent)
    spawn, first, second, finish = [
        route_waypoint(index, x, y)
        for index, (x, y) in enumerate([(0, 0), (20, 0), (20, 20), (1, 0)])
    ]
    agent._map = MagicMock()
    agent._map.get_waypoint.side_effect = lambda location: next(
        point
        for point in (spawn, first, second, finish)
        if point.transform.location is location
    )
    agent._ego_pos = spawn.transform
    agent._local_planner = MagicMock()
    agent.initial_global_route = None
    agent._trace_route = MagicMock(
        side_effect=lambda start, end: [(start, RoadOption.LANEFOLLOW)]
    )

    agent.set_destination(
        spawn.transform.location,
        finish.transform.location,
        clean=True,
        route_waypoints=(first.transform.location, second.transform.location),
    )

    assert agent._trace_route.call_args_list == [
        call(spawn, first),
        call(first, second),
        call(second, finish),
    ]
    assert [point for point, _ in agent.initial_global_route] == [
        spawn,
        first,
        second,
        finish,
    ]
    agent._local_planner.set_global_plan.assert_called_once_with(
        agent.initial_global_route, True
    )
    assert agent.end_waypoint is finish
    assert not agent.is_close_to_destination()
    agent._advance_route_waypoints(second, second.transform.location)
    assert list(agent._route_waypoints) == [first, second]
    agent._advance_route_waypoints(first, first.transform.location)
    agent._ego_pos = first.transform
    agent.set_destination(
        first.transform.location, finish.transform.location, clean=True, end_reset=False
    )
    assert list(agent._route_waypoints) == [second]
    agent._advance_route_waypoints(second, second.transform.location)
    agent._ego_pos = second.transform
    assert not agent.is_close_to_destination()
    agent._ego_pos = finish.transform
    assert agent.is_close_to_destination()
