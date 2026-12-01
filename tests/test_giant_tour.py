import unittest
from unittest.mock import patch

import solver
from giant_tour import Decoder
from test_solver import ready


class GiantTourTests(unittest.TestCase):
    def test_decode_prices_one_plan_with_unavoidable_shortfall(self):
        inst = ready()
        inst['model'].update(fleet_mix_is_decision=False, min_stops_per_trip=3,
                             max_stops_per_trip=3, time_horizon_minutes=60, volume_buffer=.1)
        inst['duration_matrix_s'] = [[(i + 2*j) * (i != j) for j in range(5)] for i in range(5)]
        decoder = Decoder(inst, .1)
        with patch.object(solver, 'evaluate_costs', wraps=solver.evaluate_costs) as price:
            plan = decoder.decode([3, 1, 4, 2])
            price.assert_called_once()
        trips = plan['transports']
        self.assertEqual(sorted(i for t in trips for i in t['customers']), [1, 2, 3, 4])
        self.assertEqual(plan['cost']['penalty_eur'], 4000)
        self.assertEqual(solver.validate_solution(inst, trips), plan['validation'])
