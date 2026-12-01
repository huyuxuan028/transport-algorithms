"""Regression checks for rejecting misleading convergence evidence."""
import copy
import unittest

from scripts.analyze_workday_paired import audit_history


class ReportingTests(unittest.TestCase):
    def setUp(self):
        self.result = dict(history=[
            dict(generation=0, combined_evaluations=32,
                 best_decoded=dict(feasible=True, total_eur=100)),
            dict(generation=1, combined_evaluations=62,
                 best_decoded=dict(feasible=True, total_eur=90)),
            dict(generation=2, combined_evaluations=92,
                 best_decoded=dict(feasible=True, total_eur=90))],
            validation=dict(cost=dict(total_eur=90)), combined_evaluations=92)

    def test_reports_last_improvement_and_retains_flat_tail(self):
        values, counts, last = audit_history(self.result)
        self.assertEqual((values, counts, last), ([100, 90, 90], [32, 62, 92], 1))

    def test_rejects_increasing_nonfinite_or_infeasible_incumbents(self):
        for field, value in [('total_eur', 101), ('total_eur', float('nan')), ('feasible', False)]:
            with self.subTest(field=field, value=value):
                result = copy.deepcopy(self.result)
                result['history'][1]['best_decoded'][field] = value
                with self.assertRaises(ValueError):
                    audit_history(result)

    def test_rejects_invalid_counts_generations_or_final_cost(self):
        for field, value in [('combined_evaluations', 31), ('generation', 7)]:
            result = copy.deepcopy(self.result)
            result['history'][1][field] = value
            with self.assertRaises(ValueError):
                audit_history(result)
        self.result['validation']['cost']['total_eur'] = 80
        with self.assertRaises(ValueError):
            audit_history(self.result)


if __name__ == '__main__':
    unittest.main()
